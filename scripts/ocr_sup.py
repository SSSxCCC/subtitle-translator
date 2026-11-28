import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from venv_paths import venv_python


def infer_language(path):
    name = path.name.lower()
    if ".eng-" in name or ".eng." in name or name.endswith(".eng.sup"):
        return "en"
    if ".jpn-" in name or ".jpn." in name:
        return "ja"
    if ".chi-" in name or ".zho-" in name:
        return "zh"
    if ".kor-" in name:
        return "ko"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output", nargs="?")
    parser.add_argument("--language", default=None)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--model", choices=["tiny", "small", "medium"], default="medium")
    args = parser.parse_args()

    source = Path(args.input).resolve()
    language = args.language or infer_language(source)
    if not language:
        raise SystemExit(
            "Cannot infer SUP language. Pass --language en, zh, ja, or ko."
        )

    output = Path(args.output).resolve() if args.output else source.with_suffix(".srt")
    if output.is_dir() or (args.output and not Path(args.output).suffix):
        output.mkdir(parents=True, exist_ok=True)
        output = output / f"{source.stem}.{language}.srt"

    with tempfile.TemporaryDirectory(prefix="subtitle-sup-") as temp_dir:
        temp = Path(temp_dir)
        labeled = temp / f"{source.stem}.{language}.sup"
        shutil.copy2(source, labeled)

        skill_dir = Path(__file__).resolve().parent.parent
        python_executable = str(venv_python(skill_dir, ".venv-ocr"))
        command = [
            python_executable,
            "-m",
            "pgsrip",
            "rip",
            "--language",
            language,
            "--engine",
            "rapidocr",
            "--rapidocr-model",
            args.model,
            "--workers",
            str(args.workers),
            "--rapidocr-workers",
            str(args.workers),
            "--tag",
            "ocr",
            "--keep-temp-files",
            "--force",
            str(labeled),
        ]
        env = os.environ.copy()
        env["TEMP"] = str(temp)
        env["TMP"] = str(temp)
        subprocess.run(command, cwd=temp, env=env, check=True)

        generated = next(temp.rglob("*.srt"), None)
        if not generated:
            raise SystemExit("PGSrip completed without generating an SRT file.")

        raw_cues_path = next(temp.rglob("ocr.json"), None)
        cues_path = next(temp.rglob("cues.json"), None)
        if not raw_cues_path or not cues_path:
            raise SystemExit("PGSrip completed without writing its cue-count diagnostics.")

        raw_data = json.loads(raw_cues_path.read_text(encoding="utf-8"))
        processed_data = json.loads(cues_path.read_text(encoding="utf-8"))
        if not isinstance(raw_data, dict) or not isinstance(processed_data, dict):
            raise SystemExit("PGSrip returned invalid cue-count diagnostics.")
        raw_cues = raw_data.get("cues")
        cues = processed_data.get("cues")
        if not isinstance(raw_cues, list) or not isinstance(cues, list):
            raise SystemExit("PGSrip returned invalid cue-count diagnostics.")
        if len(raw_cues) != len(cues):
            raise SystemExit(
                f"Subtitle cue count changed during post-processing "
                f"({len(raw_cues)} before, {len(cues)} after)."
            )
        if not cues:
            raise SystemExit("PGSrip found no subtitle image cues.")

        blocks = []
        unreadable = 0
        for index, cue in enumerate(cues, start=1):
            if not isinstance(cue, dict):
                raise SystemExit("PGSrip returned an invalid subtitle cue.")
            start, end = cue.get("start"), cue.get("end")
            text = cue.get("text")
            if not isinstance(start, str) or not isinstance(end, str):
                raise SystemExit("PGSrip returned a cue without valid timestamps.")
            if not isinstance(text, str) or not text.strip():
                text = "[OCR FAILED]"
                unreadable += 1
            blocks.append(f"{index}\r\n{start} --> {end}\r\n{text}")

        rendered = "\r\n\r\n".join(blocks) + "\r\n"
        if sum("-->" in line for line in rendered.splitlines()) != len(cues):
            raise SystemExit("Generated SRT cue count does not match the PGS image cue count.")

        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8", newline="") as srt_file:
            srt_file.write(rendered)

    print(output)
    if unreadable:
        print(
            f"Warning: OCR could not read {unreadable} of {len(cues)} subtitle cues; "
            "those cues were retained as [OCR FAILED].",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
