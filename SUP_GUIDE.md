# PGS/SUP Subtitle Processing

## Toolchain

PGS (`.sup`) is an image-based subtitle format. Text extraction requires OCR.

Use RapidOCR as the default. Tesseract can be used as an independent cross-check, but neither engine is universally more accurate.

This Skill currently supports Windows only. Run `scripts/setup.ps1` in PowerShell to create separate OCR and translation virtual environments so NumPy version differences do not interfere.

## Language Handling

Raw SUP files commonly lack a useful language track name and may report `und`.

PGSrip parses the language from the source filename. To force OCR language:

1. Copy the `.sup` to a temporary name containing a valid IETF language token.
2. Examples:
   - `Hawkeye-S01E01.eng.sup`
   - `movie.zh.sup`
   - `movie.jpn.sup`
3. Use `--language en` only after the filename has been rewritten.

Do not pass `--language en` to the original raw SUP while the filename reports `und`; PGSrip will filter the track.

## OCR Command

```powershell
python -m pgsrip rip --language en --engine rapidocr --rapidocr-model medium --workers 4 --rapidocr-workers 4 --tag ocr --force FILE.eng.sup
```

Do not use Cleanit's default `default` tag for source OCR: it includes `no-sdh` and `tidy` rules that remove sound-description and short-interjection cues. The `ocr_sup.py` wrapper uses only OCR normalization rules, checks PGSrip's pre/post-processing cue counts, and keeps unreadable cues as `[OCR FAILED]` instead of silently dropping them.

For six-core/twelve-thread systems, the safest parallel profile is:

- 3 episode processes
- `--workers 4`
- `--rapidocr-workers 4`

Reduce worker count if memory pressure occurs.

## Translation

The Copilot agent translates the OCR'd SRT directly, in durable batches of 150–250 cues written to `<output>.parts\` as soon as each batch is translated (see SKILL.md step 5). Cue indices and timestamps are preserved from the OCR'd SRT; only text lines are translated. A project glossary file and `TRANSLATION_GUIDANCE.md` keep terminology consistent across batches and context compaction.

```powershell
# 1. OCR the SUP to SRT
& "$skillRoot\.venv-ocr\Scripts\python.exe" "$skillRoot\scripts\ocr_sup.py" input.eng.sup output_dir --language en
# 2. The agent translates output_dir\input.en.srt in batches, then concatenates the parts into output.zh.srt
```

For bilingual subtitles, run `scripts\bilingual_merge.py` on the source and translated SRT after translation completes. The merged format is:

```text
中文字幕
English subtitle
```

Keep source and target text together inside the same cue.

## Verification

Check:

- A cue count greater than zero.
- The OCR wrapper preserves the number of subtitle image cues; unreadable cues are explicitly marked `[OCR FAILED]`.
- The final file starts with cue `1`.
- Timecodes were not altered.
- The output is UTF-8.
- OCR line breaks and names are reviewed; machine OCR should not be treated as exact transcription.
- Run `scripts/subtitle_qa.py` against the OCR SRT and bilingual SRT. The tool flags text corruption, source/timing mismatch, English residue in Chinese translations, and missing Chinese characters.
- QA cannot judge semantic accuracy; manually review idioms, negation, names, and context-sensitive short lines.
- Apply reviewed OCR fixes using `scripts/repair_subtitles.py` and a JSON map of 1-based cue numbers to corrected English text; rerun QA after repairs.
