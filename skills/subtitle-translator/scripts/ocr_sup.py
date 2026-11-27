import argparse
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
            "--force",
            str(labeled),
        ]
        subprocess.run(command, cwd=temp, check=True)

        generated = next(temp.rglob("*.srt"), None)
        if not generated:
            raise SystemExit("PGSrip completed without generating an SRT file.")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(generated), str(output))

    print(output)


if __name__ == "__main__":
    main()
