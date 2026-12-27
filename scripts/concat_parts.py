"""Concatenate translated SRT part files into the final output.

Usage: concat_parts.py PARTS_DIR OUT.srt

Reads all *.srt files in PARTS_DIR in sorted (zero-padded) order, strips
trailing whitespace from each part, joins them with exactly one blank line
between cues, and writes UTF-8 without BOM. Prints the total cue count.

This replaces ad-hoc PowerShell concatenation, which can introduce stray
blank lines at part seams (e.g. between a cue index and its timestamp).
"""
import glob
import io
import os
import re
import sys

INDEX_RE = re.compile(r"(?m)^(\d+)\r?$\n(?=\d{2}:\d{2}:\d{2},\d{3} --> )")


def main():
    if len(sys.argv) != 3:
        print("usage: concat_parts.py PARTS_DIR OUT.srt", file=sys.stderr)
        return 2
    parts_dir, out_path = sys.argv[1], sys.argv[2]
    parts = sorted(glob.glob(os.path.join(parts_dir, "*.srt")))
    if not parts:
        print("no part files found in %s" % parts_dir, file=sys.stderr)
        return 1
    blocks = []
    for p in parts:
        text = io.open(p, encoding="utf-8-sig").read().strip()
        if text:
            blocks.append(text)
    if not blocks:
        print("all part files are empty", file=sys.stderr)
        return 1
    # Normalize line endings inside each part, then join with one blank line.
    normalized = [re.sub(r"\r\n?", "\n", b) for b in blocks]
    content = "\n\n".join(normalized) + "\n"
    with io.open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    indices = [int(m.group(1)) for m in INDEX_RE.finditer(content)]
    expected = list(range(1, len(indices) + 1))
    status = "sequential" if indices == expected else "NON-SEQUENTIAL"
    print("wrote %s: %d cues, indices %s" % (out_path, len(indices), status))
    return 0 if indices == expected else 1


if __name__ == "__main__":
    sys.exit(main())