import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--source", default="en")
    parser.add_argument("--target", default="zh")
    parser.add_argument("--bilingual", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    skill_dir = Path(__file__).resolve().parent
    source_sup = Path(args.input).resolve()
    destination = Path(args.output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    srt_dir = destination.parent / ".sup-ocr-temp"
    srt_dir.mkdir(parents=True, exist_ok=True)
    extracted = srt_dir / f"{source_sup.stem}.{args.source}.srt"

    subprocess.run(
        [
            sys.executable,
            str(skill_dir / "ocr_sup.py"),
            str(source_sup),
            str(extracted),
            "--language",
            args.source,
            "--workers",
            str(args.workers),
        ],
        check=True,
    )
    translated = srt_dir / f"{source_sup.stem}.{args.source}-{args.target}.srt"
    translate_command = [
        sys.executable,
        str(skill_dir / "subtitle_translate.py"),
        str(extracted),
        str(translated),
        "--source",
        args.source,
        "--target",
        args.target,
    ]
    if args.bilingual:
        translate_command.append("--bilingual")

    subprocess.run(
        translate_command,
        check=True,
    )

    import shutil

    shutil.move(str(translated), str(destination))
    for temp in srt_dir.iterdir():
        temp.unlink(missing_ok=True)
    srt_dir.rmdir()
    print(destination)


if __name__ == "__main__":
    main()
