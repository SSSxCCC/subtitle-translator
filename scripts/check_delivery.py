"""Verify a subtitle delivery set (SRT): source vs translated vs bilingual.

Usage:
  check_delivery.py SOURCE.srt TRANSLATED.srt [--bilingual BILINGUAL.srt]
                    [--target zh] [--json REPORT.json]

Checks:
  - every file decodes as strict UTF-8 and contains no U+FFFD
  - cue indices are sequential 1..N in each raw file
  - every index line is preceded by a blank line (valid SRT block structure)
  - translated/bilingual cue counts match the source
  - timestamps are identical to the source, cue by cue
  - bilingual text equals translated text (target first) followed by
    source text (source second), per cue (catches stale or swapped merges)
  - with --target zh: flags bilingual cues containing no Chinese when the
    source cue contains letters

Exit code: 0 = all checks pass, 1 = at least one finding.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import pysrt

INDEX_RE = re.compile(r"(?m)^(\d+)\r?$\n(?=\d{2}:\d{2}:\d{2},\d{3} --> )")
CJK_RE = re.compile(r"[\u3400-\u9fff]")
LETTER_RE = re.compile(r"[A-Za-z]")


def norm_lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def inspect_file(path, findings, label):
    """Raw-text checks plus pysrt parse. Returns SubRipFile or None."""
    entry = {"file": str(path), "label": label}
    try:
        raw = Path(path).read_bytes().decode("utf-8", errors="strict")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append(dict(entry, issue="read_or_utf8_error", detail=str(exc)))
        return None
    if "\ufffd" in raw:
        findings.append(dict(entry, issue="replacement_character"))
    had_bom = raw.startswith("\ufeff")
    if had_bom:
        raw = raw.lstrip("\ufeff")
    try:
        if had_bom:
            # pysrt.open() mis-handles a leading BOM in this version, and it
            # cannot parse StringIO objects; from_string() takes the already
            # decoded (BOM-stripped) text directly.
            subs = pysrt.SubRipFile.from_string(raw)
        else:
            subs = pysrt.open(str(path), encoding="utf-8")
    except Exception as exc:
        findings.append(dict(entry, issue="parse_error", detail=str(exc)))
        return None
    indices = [int(m) for m in INDEX_RE.findall(raw)]
    if indices and indices != list(range(1, len(indices) + 1)):
        findings.append(
            dict(entry, issue="non_sequential_indices", count=len(indices))
        )
    # Structural check: every index line must be preceded by a blank line
    # (or start the file). Catches seam defects from part concatenation,
    # where a missing blank line makes parsers merge two cues or absorb
    # the index into the previous cue's text.
    lines = raw.splitlines()
    ts_line_re = re.compile(r"^\d{2}:\d{2}:\d{2},\d{3} --> ")
    missing_blank = 0
    for i, l in enumerate(lines):
        if re.match(r"^\d+$", l) and i + 1 < len(lines) and ts_line_re.match(lines[i + 1]):
            if i > 0 and lines[i - 1].strip() != "":
                missing_blank += 1
    if missing_blank:
        findings.append(
            dict(entry, issue="missing_blank_line_before_index", count=missing_blank)
        )
    return subs


def main():
    parser = argparse.ArgumentParser(
        description="Verify subtitle delivery: counts, timestamps, encoding, bilingual order."
    )
    parser.add_argument("source")
    parser.add_argument("translated")
    parser.add_argument("--bilingual")
    parser.add_argument("--target", default="zh")
    parser.add_argument("--json", dest="json_path")
    args = parser.parse_args()

    findings = []
    source = inspect_file(args.source, findings, "source")
    translated = inspect_file(args.translated, findings, "translated")
    bilingual = (
        inspect_file(args.bilingual, findings, "bilingual") if args.bilingual else None
    )

    def compare(name, subs):
        if subs is None or source is None:
            return
        if len(subs) != len(source):
            findings.append(
                {
                    "label": name,
                    "issue": "cue_count_mismatch",
                    "source_cues": len(source),
                    "cues": len(subs),
                }
            )
        for i, (a, b) in enumerate(zip(source, subs), 1):
            if (a.start, a.end) != (b.start, b.end):
                findings.append({"label": name, "issue": "timestamp_mismatch", "cue": i})

    compare("translated", translated)
    compare("bilingual", bilingual)

    if (
        bilingual is not None
        and source is not None
        and translated is not None
        and len(source) == len(translated) == len(bilingual)
    ):
        is_zh = args.target.lower().startswith("zh")
        for i, (src, zh, bi) in enumerate(zip(source, translated, bilingual), 1):
            expected = norm_lines(zh.text) + norm_lines(src.text)
            actual = norm_lines(bi.text)
            if actual != expected:
                findings.append(
                    {
                        "label": "bilingual",
                        "issue": "content_order_mismatch",
                        "cue": i,
                        "expected": expected[:4],
                        "actual": actual[:4],
                    }
                )
            elif is_zh and not CJK_RE.search(bi.text) and LETTER_RE.search(src.text):
                findings.append(
                    {
                        "label": "bilingual",
                        "issue": "no_chinese_in_cue",
                        "cue": i,
                        "text": bi.text[:80],
                    }
                )

    report = {
        "source": str(Path(args.source)),
        "translated": str(Path(args.translated)),
        "bilingual": str(Path(args.bilingual)) if args.bilingual else None,
        "source_cues": len(source) if source is not None else None,
        "translated_cues": len(translated) if translated is not None else None,
        "bilingual_cues": len(bilingual) if bilingual is not None else None,
        "finding_count": len(findings),
        "findings": findings,
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_path:
        Path(args.json_path).write_text(rendered, encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "findings"}
    print(json.dumps(summary, ensure_ascii=True))
    for finding in findings[:50]:
        print("FINDING " + json.dumps(finding, ensure_ascii=True))
    if len(findings) > 50:
        print(f"... and {len(findings) - 50} more findings (see --json report)")
    print("PASS" if not findings else "FAIL")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())