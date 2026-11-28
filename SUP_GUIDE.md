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

Use local Qwen. It sends adjacent cue batches for context while keeping cue IDs and timestamps outside the model. When a CUDA-enabled runtime and device are available, it offloads inference to the GPU; otherwise it explicitly falls back to CPU.

Install missing runtimes and the Qwen model on Windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_qwen.ps1
python scripts/subtitle_translate.py input.en.srt output.zh.srt --source en --target zh
```

The installer stores the model and CPU fallback under the skill's `assets` directory. When the installed NVIDIA driver reports a GPU on Windows x64, it also downloads the CUDA-enabled runtime there; the CUDA libraries are bundled, but the NVIDIA driver is required. Python wheels and Hugging Face cache files go under `.cache`; the OCR models stay within `.venv-ocr`. Runtime environment variables are set to these skill-local paths.

For bilingual output, add `--bilingual`.

For bilingual subtitles:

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
