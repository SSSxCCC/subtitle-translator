import argparse
import json
import re
import sys
from pathlib import Path

import pysrt


CORRUPT = re.compile(r"[\ufffd\ue000-\uf8ff]")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def main():
    parser = argparse.ArgumentParser(
        description="Check bilingual SRT timing, alignment, and suspicious OCR/text."
    )
    parser.add_argument("source", help="Source-language SRT used to create the translation")
    parser.add_argument("bilingual", help="Translated SRT with target text above source text")
    parser.add_argument("--target", default="zh")
    parser.add_argument("--json", dest="json_path")
    args = parser.parse_args()

    source = pysrt.open(args.source, encoding="utf-8")
    bilingual = pysrt.open(args.bilingual, encoding="utf-8")
    findings = []

    if len(source) != len(bilingual):
        findings.append(
            {
                "cue": None,
                "issue": "cue_count_mismatch",
                "source_count": len(source),
                "output_count": len(bilingual),
            }
        )

    for index, (original, output) in enumerate(zip(source, bilingual), 1):
        cue_findings = []
        if (original.start, original.end) != (output.start, output.end):
            cue_findings.append("timestamp_mismatch")
        if CORRUPT.search(original.text) or CORRUPT.search(output.text):
            cue_findings.append("replacement_or_private_use_character")
        if original.text.strip() and not output.text.strip():
            cue_findings.append("empty_output")

        if output.text.endswith(original.text):
            target_text = output.text[: -len(original.text)].rstrip()
        else:
            target_text = ""
            if original.text.strip():
                cue_findings.append("source_text_not_preserved_exactly")

        if args.target.lower().startswith("zh"):
            if target_text and not re.search(r"[\u3400-\u9fff]", target_text):
                cue_findings.append("no_chinese_characters_in_translation")
            elif target_text and LATIN_WORD.search(target_text):
                cue_findings.append("review_english_residue")

        if cue_findings:
            findings.append(
                {
                    "cue": index,
                    "start": str(output.start),
                    "end": str(output.end),
                    "issues": sorted(set(cue_findings)),
                    "source": original.text,
                    "output": output.text,
                }
            )

    report = {
        "source": str(Path(args.source)),
        "bilingual": str(Path(args.bilingual)),
        "source_cues": len(source),
        "output_cues": len(bilingual),
        "finding_count": len(findings),
        "findings": findings,
    }

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_path:
        Path(args.json_path).write_text(rendered, encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
