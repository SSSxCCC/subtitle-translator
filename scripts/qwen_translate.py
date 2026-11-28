import argparse
from functools import lru_cache
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pysubs2


TAG_PATTERN = re.compile(r"(\{[^}]*\}|\\N|\\n)")
UNKNOWN_TAG_PATTERN = re.compile(r"__SUBTITLE_TAG_[A-Za-z0-9_]*")
CORRUPT_PATTERN = re.compile(r"[\ufffd\ue000-\uf8ff]")


def reserve_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def request_json(url, payload=None, timeout=30):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Local llama-server HTTP {error.code}: {detail}") from error


def await_server(base_url, process, timeout):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        if process and process.poll() is not None:
            raise RuntimeError(
                f"llama-server exited early with code {process.returncode}"
            )
        try:
            health = request_json(f"{base_url}/health", timeout=3)
            if health.get("status") == "ok":
                return
        except Exception as error:
            last_error = error
        time.sleep(2)
    raise TimeoutError(f"llama-server did not become ready: {last_error}")


def stop_server(process):
    if not process:
        return
    if process.poll() is None:
        try:
            process.terminate()
        except OSError:
            if process.poll() is None:
                raise
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def cuda_devices(executable):
    try:
        result = subprocess.run(
            [str(executable), "--list-devices"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return "", f"could not inspect CUDA devices: {error}"

    output = f"{result.stdout}\n{result.stderr}".strip()
    devices = [
        line.strip()
        for line in output.splitlines()
        if re.search(r"\bCUDA\d*\s*:", line, re.IGNORECASE)
    ]
    if result.returncode != 0:
        return "", f"--list-devices exited with code {result.returncode}: {output}"
    if not devices:
        return "", output or "no CUDA devices reported"
    return ", ".join(devices), ""


def start_server(executable, model, threads, gpu_layers, timeout):
    port = reserve_port()
    base_url = f"http://127.0.0.1:{port}"
    process = subprocess.Popen(
        [
            str(executable),
            "--model",
            str(Path(model).resolve()),
            "--threads",
            str(threads),
            "--ctx-size",
            "8192",
            "--n-gpu-layers",
            str(gpu_layers),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--reasoning",
            "off",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        await_server(base_url, process, timeout)
    except (OSError, RuntimeError, TimeoutError) as error:
        stop_server(process)
        raise RuntimeError(
            f"llama-server failed to start from {executable}: {error}"
        ) from error
    return process, base_url


def start_preferred_server(args):
    gpu_candidates = []
    for candidate in (
        args.gpu_llama_server,
        args.llama_server,
        shutil.which("llama-server"),
    ):
        if candidate and candidate not in gpu_candidates:
            gpu_candidates.append(candidate)

    diagnostics = []
    for executable in gpu_candidates:
        if not Path(executable).is_file():
            diagnostics.append(f"GPU runtime not found: {executable}")
            continue
        devices, detail = cuda_devices(executable)
        if not devices:
            diagnostics.append(f"No usable CUDA device in {executable}: {detail}")
            continue
        try:
            process, base_url = start_server(
                executable,
                args.model,
                args.threads,
                gpu_layers=99,
                timeout=min(args.startup_timeout, 60),
            )
        except (OSError, RuntimeError, TimeoutError) as error:
            diagnostics.append(f"GPU startup failed for {executable}: {error}")
            continue
        print(f"Using GPU inference: {devices}", file=sys.stderr)
        return process, base_url

    cpu_candidates = []
    for candidate in (
        args.llama_server,
        shutil.which("llama-server"),
        args.gpu_llama_server,
        *gpu_candidates,
    ):
        if candidate and candidate not in cpu_candidates:
            cpu_candidates.append(candidate)

    cpu_errors = []
    for executable in cpu_candidates:
        if not Path(executable).is_file():
            cpu_errors.append(f"CPU fallback runtime not found: {executable}")
            continue
        try:
            process, base_url = start_server(
                executable,
                args.model,
                args.threads,
                gpu_layers=0,
                timeout=args.startup_timeout,
            )
        except (OSError, RuntimeError, TimeoutError) as error:
            cpu_errors.append(str(error))
            continue
        reason = "; ".join(diagnostics) if diagnostics else "no CUDA runtime configured"
        print(
            f"GPU inference unavailable; using CPU fallback ({reason}).",
            file=sys.stderr,
        )
        return process, base_url

    details = "; ".join(diagnostics + cpu_errors)
    raise RuntimeError(f"Could not start a GPU or CPU llama-server: {details}")


def encoded_text(text, cue_id):
    tags = []

    def replace(match):
        token = f"__SUBTITLE_TAG_{cue_id}_{len(tags)}__"
        tags.append((token, match.group(0), match.start(), len(text)))
        return token

    return TAG_PATTERN.sub(replace, text), tags


def restore_tags(text, tags):
    warnings = []
    missing = []
    for token, original, source_position, source_length in tags:
        occurrences = text.count(token)
        if occurrences == 0:
            if original in {r"\N", r"\n"}:
                warnings.append("dropped missing line-break marker")
            else:
                missing.append((original, source_position, source_length))
                warnings.append(f"restored missing format marker {original!r}")
            continue
        prefix, _, suffix = text.partition(token)
        text = prefix + original + suffix.replace(token, "")
        if occurrences > 1:
            warnings.append(f"removed {occurrences - 1} duplicate format marker(s)")

    malformed = UNKNOWN_TAG_PATTERN.findall(text)
    if malformed:
        text = UNKNOWN_TAG_PATTERN.sub("", text)
        warnings.append(f"removed {len(malformed)} unknown format marker(s)")

    # Reinsert missing markers at their source-relative positions in the translation.
    insertions = [
        (
            round(source_position / max(source_length, 1) * len(text)),
            source_position,
            original,
        )
        for original, source_position, source_length in missing
    ]
    for position, _, original in sorted(insertions, reverse=True):
        text = text[:position] + original + text[position:]

    return text.strip(), warnings


def extract_json(content):
    start = content.find("{")
    if start < 0:
        raise ValueError("Model response did not contain a JSON object")
    value, _ = json.JSONDecoder().raw_decode(content[start:])
    return value


@lru_cache(maxsize=1)
def load_translation_guidance():
    guidance_path = Path(__file__).resolve().parent.parent / "TRANSLATION_GUIDANCE.md"
    guidance = guidance_path.read_text(encoding="utf-8").strip()
    if not guidance:
        raise ValueError(f"Shared translation guidance is empty: {guidance_path}")
    return guidance


def translate_batch(base_url, source_language, target_language, batch):
    cues = [{"id": str(index), "text": text} for index, text, _ in batch]
    target_name = (
        "natural Simplified Chinese"
        if target_language.lower() in {"zh", "zh-cn", "zh-hans"}
        else target_language
    )
    style_guidance = (
        "\nApply this shared translation and proofreading guidance:\n"
        f"{load_translation_guidance()}"
        if target_language.lower() in {"zh", "zh-cn", "zh-hans"}
        else " Translate idioms by meaning, not word-for-word."
    )
    payload = {
        "model": "qwen3-local",
        "messages": [
            {
                "role": "system",
                "content": (
                    f"Translate subtitle cues from {source_language} into "
                    f"{target_name}. Use neighboring lines as context. Keep each "
                    "translation concise, natural, and faithful to the speaker's "
                    f"intent.{style_guidance} Return only a JSON object with a "
                    "'translations' array. "
                    "Each item must contain the exact input id and one translated "
                    "text. Preserve any __SUBTITLE_TAG_...__ tokens exactly once. "
                    "Do not add explanations or copy the source text."
                ),
            },
            {
                "role": "user",
                "content": json.dumps({"cues": cues}, ensure_ascii=False),
            },
        ],
        "temperature": 0.1,
        "max_tokens": max(256, len(batch) * 128),
        "response_format": {"type": "json_object"},
    }
    response = request_json(
        f"{base_url}/v1/chat/completions", payload=payload, timeout=300
    )
    content = response["choices"][0]["message"]["content"]
    result = extract_json(content)
    translations = result.get("translations")
    if translations is None:
        translations = result.get("cues")
    if not isinstance(translations, list):
        raise ValueError("Model response did not contain a translations or cues array")
    if len(translations) != len(batch):
        raise ValueError("Model returned a different number of subtitle translations")

    expected_ids = {str(index) for index, _, _ in batch}
    translated = {}
    for item in translations:
        if not isinstance(item, dict) or not {"id", "text"} <= set(item):
            raise ValueError("Model returned a translation without id/text fields")
        cue_id = str(item["id"])
        if cue_id not in expected_ids or cue_id in translated:
            raise ValueError(f"Model returned an unexpected or duplicate cue id: {cue_id}")
        text = item["text"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Model returned an empty translation for cue {cue_id}")
        translated[cue_id] = text.strip()
    if set(translated) != expected_ids:
        raise ValueError("Model did not return every requested subtitle cue id")

    return translated


def main():
    skill_dir = Path(__file__).resolve().parent.parent
    asset_dir = skill_dir / "assets"
    default_model = asset_dir / "models" / "qwen3-8b" / "Qwen3-8B-Q4_K_M.gguf"
    default_cpu_server = (
        asset_dir / "runtimes" / "llama-cpu" / "llama-server.exe"
    )
    default_gpu_server = (
        asset_dir / "runtimes" / "llama-cuda" / "llama-server.exe"
    )
    parser = argparse.ArgumentParser(
        description="Translate subtitle cues with a local Qwen GGUF model."
    )
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--source", default="en")
    parser.add_argument("--target", default="zh")
    parser.add_argument("--bilingual", action="store_true")
    parser.add_argument("--encoding", default="utf-8")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--threads", type=int, default=min(os.cpu_count() or 4, 6))
    parser.add_argument("--model", default=str(default_model))
    parser.add_argument("--llama-server", default=str(default_cpu_server))
    parser.add_argument(
        "--gpu-llama-server",
        default=str(default_gpu_server) if default_gpu_server.is_file() else None,
    )
    parser.add_argument("--server-url", default=os.environ.get("LLAMA_SERVER_URL"))
    parser.add_argument("--startup-timeout", type=int, default=240)
    args = parser.parse_args()

    if args.batch_size < 1:
        parser.error("--batch-size must be at least 1")
    source_path = Path(args.input)
    output_path = Path(args.output)
    subtitles = pysubs2.load(str(source_path), encoding=args.encoding)
    events = [
        (index, event)
        for index, event in enumerate(subtitles.events)
        if not event.is_comment and event.text.strip()
    ]
    if not events:
        raise ValueError("Subtitle file contains no translatable cues")

    server_process = None
    base_url = args.server_url
    if not base_url:
        if not args.model:
            raise SystemExit(
                "Set QWEN3_MODEL or pass --model with the GGUF model path."
            )
        if not args.gpu_llama_server and not args.llama_server:
            discovered_server = shutil.which("llama-server")
            if not discovered_server:
                raise SystemExit(
                    "Set LLAMA_SERVER_GPU_PATH and/or LLAMA_SERVER_PATH, "
                    "or pass --gpu-llama-server/--llama-server."
                )
            args.llama_server = discovered_server
        server_process, base_url = start_preferred_server(args)

    try:
        await_server(base_url.rstrip("/"), server_process, args.startup_timeout)
        base_url = base_url.rstrip("/")
        translated = {}
        for offset in range(0, len(events), args.batch_size):
            batch_events = events[offset : offset + args.batch_size]
            batch = []
            tags_by_id = {}
            for index, (event_index, event) in enumerate(batch_events):
                cue_id = str(event_index + 1)
                safe_text, tags = encoded_text(event.text, cue_id)
                batch.append((cue_id, safe_text, event))
                tags_by_id[cue_id] = tags

            results = translate_batch(
                base_url, args.source, args.target, batch
            )
            for cue_id, text in results.items():
                restored, tag_warnings = restore_tags(text, tags_by_id[cue_id])
                if tag_warnings:
                    print(
                        f"Warning: repaired cue {cue_id} formatting: "
                        + "; ".join(tag_warnings),
                        file=sys.stderr,
                    )
                if CORRUPT_PATTERN.search(restored):
                    print(
                        f"Warning: cue {cue_id} contains a replacement or "
                        "private-use character; review it in subtitle QA.",
                        file=sys.stderr,
                    )
                translated[int(cue_id)] = restored

        for event_index, event in events:
            target_text = translated[event_index + 1]
            if args.bilingual:
                event.text = f"{target_text}\\N{event.text}"
            else:
                event.text = target_text

        output_path.parent.mkdir(parents=True, exist_ok=True)
        subtitles.save(str(output_path), encoding=args.encoding)
        print(output_path)
    finally:
        stop_server(server_process)


if __name__ == "__main__":
    main()
