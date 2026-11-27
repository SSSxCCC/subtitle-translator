---
name: subtitle-translator
description: Translate subtitles between languages and formats, including PGS/SUP image subtitles. Use when the user asks to translate SRT, ASS, SSA, VTT, SUB, or SUP subtitles, create bilingual subtitles, OCR SUP subtitles, or batch-process subtitle files.
---

# Subtitle Translator

Use this skill for text subtitle translation and PGS/SUP OCR-to-translation workflows.

## Workflow

1. Inspect the input:
   - `.srt`, `.ass`, `.ssa`, `.vtt`, `.sub`, `.mpl2`: use `scripts/subtitle_translate.py`.
   - `.sup`: use `scripts/ocr_sup.py`, then translate the generated SRT.
   - Batch input: process files in sorted order and show one concise result summary.

2. Ask or infer these values:
   - Source language as an IETF code, for example `en`, `zh`, `ja`, or `ko`.
   - Target language as an IETF code.
   - Output format, if explicitly requested.
   - Bilingual? Default to translated-only unless the user asks for dual language.

3. Run the smallest script needed:
   - Setup Windows dependencies: `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
   - Install the local Qwen model/runtime on Windows: `powershell -ExecutionPolicy Bypass -File scripts/install_qwen.ps1`
   - Translate text subtitles with local Qwen: `python scripts/subtitle_translate.py INPUT OUTPUT --source en --target zh --backend qwen`
   - The Qwen backend needs `QWEN3_MODEL` and `LLAMA_SERVER_PATH` set, or pass `--model` and `--llama-server`.
   - Argos is retained only as an explicit fallback: add `--backend argos`.
   - OCR a SUP: `python scripts/ocr_sup.py INPUT OUTPUT_OR_DIRECTORY --language en`
   - Translate SUP directly:
     `python scripts/translate_sup.py INPUT OUTPUT_OR_DIRECTORY --source en --target zh`

4. For multilingual or unknown SUP language tags, prefer the SUP filename language token (`eng`, `en`, `zh`, `jpn`) or ask. Never assume `und` means English.

5. Verify:
   - Output file count and cue/event count.
   - Timestamps are unchanged.
   - Output encoding is UTF-8.
   - Bilingual output places target text first and source text second.
   - If the model or local llama-server is unavailable, report the error rather than silently falling back to another translator.

6. Final check-and-correction pass (required):
   - Run `python scripts/subtitle_qa.py SOURCE.srt OUTPUT.srt --target TARGET --json OUTPUT.qa.json`.
   - Review every finding, especially replacement characters (`�`), private-use OCR glyphs, source text not preserved, English residue, and missing target-script characters.
   - QA is heuristic: manually spot-check meaning, idioms, names, negation, and speaker intent even when it reports zero findings.
   - Correct OCR/source transcription with `scripts/repair_subtitles.py SOURCE.srt OUTPUT.srt --corrections corrections.json`; the JSON maps 1-based cue numbers to reviewed source text. For translation-only issues, regenerate the affected cue from the corrected source.
   - Run QA again. Do not claim the subtitle is clean while findings remain; report unresolved items and preserve the QA report.

For SUP-specific implementation details, limitations, and parallel OCR settings, read `SUP_GUIDE.md`.
