import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("ARGOS_CHUNK_TYPE", "SPACY")
from venv_paths import venv_python


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--source", default="en")
    parser.add_argument("--target", default="zh")
    parser.add_argument("--bilingual", action="store_true")
    parser.add_argument("--encoding", default="utf-8")
    parser.add_argument("--backend", choices=["qwen", "argos"], default="qwen")
    parser.add_argument("--model")
    parser.add_argument("--llama-server")
    parser.add_argument("--server-url")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--threads", type=int, default=min(os.cpu_count() or 4, 6))
    args = parser.parse_args()

    source = Path(args.input)
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)

    script_dir = Path(__file__).resolve().parent
    translation_python = venv_python(script_dir.parent, ".venv-translate")
    if args.backend == "qwen":
        command = [
            str(translation_python),
            str(script_dir / "qwen_translate.py"),
            str(source),
            str(destination),
            "--source",
            args.source,
            "--target",
            args.target,
            "--encoding",
            args.encoding,
            "--batch-size",
            str(args.batch_size),
            "--threads",
            str(args.threads),
        ]
        if args.bilingual:
            command.append("--bilingual")
        if args.model:
            command.extend(["--model", args.model])
        if args.llama_server:
            command.extend(["--llama-server", args.llama_server])
        if args.server_url:
            command.extend(["--server-url", args.server_url])
        subprocess.run(command, check=True)
        return

    if Path(sys.executable).resolve() != translation_python.resolve():
        command = [
            str(translation_python),
            str(script_dir / "_translate_subtitles_worker.py"),
            str(source),
            str(destination),
            "--source",
            args.source,
            "--target",
            args.target,
            "--encoding",
            args.encoding,
        ]
        if args.bilingual:
            command.append("--bilingual")
        subprocess.run(command, check=True)
        print(destination)
        return

    import pysubs2
    import argostranslate.translate as argos

    markup = re.compile(r"(\{[^}]*\}|\\N|\\n)")

    def translate(text, source, target):
        parts = markup.split(text)
        translated = []
        for part in parts:
            if not part or markup.fullmatch(part):
                translated.append(part)
                continue
            translated.append(argos.translate(part, source, target))
        return "".join(translated).strip()

    subs = pysubs2.load(str(source), encoding=args.encoding)
    for event in subs.events:
        if not event.is_comment and event.text.strip():
            original = event.text.strip()
            translated = translate(original, args.source, args.target)
            event.text = f"{translated}\\N{original}" if args.bilingual else translated

    subs.save(str(destination), encoding=args.encoding)
    print(destination)


if __name__ == "__main__":
    main()
