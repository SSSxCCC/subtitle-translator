import argparse
import os
import subprocess
from pathlib import Path

from venv_paths import venv_python


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--source", default="en")
    parser.add_argument("--target", default="zh")
    parser.add_argument("--bilingual", action="store_true")
    parser.add_argument("--encoding", default="utf-8")
    parser.add_argument("--model")
    parser.add_argument("--llama-server")
    parser.add_argument("--gpu-llama-server")
    parser.add_argument("--server-url")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--threads", type=int, default=min(os.cpu_count() or 4, 6))
    args = parser.parse_args()

    source = Path(args.input)
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)

    script_dir = Path(__file__).resolve().parent
    translation_python = venv_python(script_dir.parent, ".venv-translate")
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
    if args.gpu_llama_server:
        command.extend(["--gpu-llama-server", args.gpu_llama_server])
    if args.server_url:
        command.extend(["--server-url", args.server_url])
    subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
