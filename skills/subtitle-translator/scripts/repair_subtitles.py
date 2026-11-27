import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pysrt


def main():
    parser = argparse.ArgumentParser(
        description="Apply reviewed source-text corrections and regenerate a bilingual SRT."
    )
    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("--source-language", default="en")
    parser.add_argument("--target-language", default="zh")
    parser.add_argument(
        "--corrections",
        help='UTF-8 JSON object mapping 1-based cue numbers to corrected source text.',
    )
    args = parser.parse_args()

    source_path = Path(args.source).resolve()
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    subtitles = pysrt.open(str(source_path), encoding="utf-8")

    if args.corrections:
        corrections = json.loads(Path(args.corrections).read_text(encoding="utf-8"))
        for cue_number, corrected_text in corrections.items():
            index = int(cue_number) - 1
            if index < 0 or index >= len(subtitles):
                raise ValueError(f"Correction cue number out of range: {cue_number}")
            subtitles[index].text = str(corrected_text)

    with tempfile.TemporaryDirectory(prefix="subtitle-repair-") as temp_dir:
        corrected_source = Path(temp_dir) / "corrected-source.srt"
        subtitles.save(str(corrected_source), encoding="utf-8")
        command = [
            sys.executable,
            str(Path(__file__).with_name("subtitle_translate.py")),
            str(corrected_source),
            str(output_path),
            "--source",
            args.source_language,
            "--target",
            args.target_language,
            "--bilingual",
        ]
        subprocess.run(command, check=True)

    print(output_path)


if __name__ == "__main__":
    main()
