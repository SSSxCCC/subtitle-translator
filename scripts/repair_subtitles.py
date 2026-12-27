import argparse
import json
import sys
from pathlib import Path

import pysrt


def main():
    parser = argparse.ArgumentParser(
        description="Apply reviewed source-text corrections and write a corrected source SRT. "
        "Re-translate the corrected cues afterwards."
    )
    parser.add_argument("source")
    parser.add_argument("output", help="Path for the corrected source SRT")
    parser.add_argument(
        "--corrections",
        help='UTF-8 JSON object mapping 1-based cue numbers to corrected source text.',
    )
    args = parser.parse_args()

    source_path = Path(args.source).resolve()
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    subtitles = pysrt.open(str(source_path), encoding="utf-8")

    corrected_cues = []
    if args.corrections:
        corrections = json.loads(Path(args.corrections).read_text(encoding="utf-8"))
        for cue_number, corrected_text in corrections.items():
            index = int(cue_number) - 1
            if index < 0 or index >= len(subtitles):
                raise ValueError(f"Correction cue number out of range: {cue_number}")
            subtitles[index].text = str(corrected_text)
            corrected_cues.append(int(cue_number))

    subtitles.save(str(output_path), encoding="utf-8")
    print(output_path)
    if corrected_cues:
        print(
            "Corrected cues: "
            + ", ".join(str(n) for n in sorted(corrected_cues))
            + " — re-translate these cues and regenerate bilingual output if needed.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
