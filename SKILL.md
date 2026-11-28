---
name: subtitle-translator
description: Translate subtitles between languages and formats, including PGS/SUP image subtitles. Use when the user asks to translate SRT, ASS, SSA, VTT, SUB, or SUP subtitles, create bilingual subtitles, OCR SUP subtitles, or batch-process subtitle files.
---

# Subtitle Translator

Use this skill for text subtitle translation and PGS/SUP OCR-to-translation workflows.

## Workflow

1. Automatically prepare the Windows environment before processing:
   - Resolve the installed skill directory and verify this is Windows with Python available. If Windows or Python is missing, stop and report what is required.
   - Resolve the installed skill directory as `$skillRoot`. If `.venv-ocr\Scripts\python.exe` or `.venv-translate\Scripts\python.exe` under `$skillRoot` is missing, run `& "$skillRoot\scripts\setup.ps1"`.
   - Resolve `QWEN3_MODEL` and `LLAMA_SERVER_PATH` first from the current process environment, then from the Windows User environment. Reuse those files when both paths exist.
   - If either model or runtime is missing, tell the user what will be downloaded, then run `& "$skillRoot\scripts\install_qwen.ps1"` and wait for it to finish. The installer preserves valid configured paths (including a model on another drive) and downloads only missing components to `%LOCALAPPDATA%`.
   - For Qwen translation, pass the resolved model and server paths explicitly to avoid relying on environment-variable refresh in an already-running Copilot process:
     `--model "$modelPath" --llama-server "$serverPath"`
   - Do not repeat setup when the environments and model already exist.

2. Inspect the input:
   - `.srt`, `.ass`, `.ssa`, `.vtt`, `.sub`, `.mpl2`: use `scripts/subtitle_translate.py`.
   - `.sup`: use `scripts/ocr_sup.py`, then translate the generated SRT.
   - Batch input: process files in sorted order and show one concise result summary.

3. Ask or infer these values:
   - Source language as an IETF code, for example `en`, `zh`, `ja`, or `ko`.
   - Target language as an IETF code.
   - Output format, if explicitly requested.
   - Bilingual? Default to translated-only unless the user asks for dual language.

4. Run the smallest script needed:
   - Setup Windows dependencies if the preflight found them missing: `& "$skillRoot\scripts\setup.ps1"`
   - Install the local Qwen model/runtime if the preflight found them missing: `& "$skillRoot\scripts\install_qwen.ps1"`
   - Translate text subtitles with local Qwen: `python "$skillRoot\scripts\subtitle_translate.py" INPUT OUTPUT --source en --target zh --backend qwen`
   - The Qwen backend needs `QWEN3_MODEL` and `LLAMA_SERVER_PATH` set, or pass `--model` and `--llama-server`.
   - Argos is retained only as an explicit fallback: add `--backend argos`.
   - OCR a SUP: `python "$skillRoot\scripts\ocr_sup.py" INPUT OUTPUT_OR_DIRECTORY --language en`
   - Translate SUP directly:
     `python "$skillRoot\scripts\translate_sup.py" INPUT OUTPUT_OR_DIRECTORY --source en --target zh`

5. For multilingual or unknown SUP language tags, prefer the SUP filename language token (`eng`, `en`, `zh`, `jpn`) or ask. Never assume `und` means English.

6. Verify:
   - Output file count and cue/event count.
   - Timestamps are unchanged.
   - Output encoding is UTF-8.
   - Bilingual output places target text first and source text second.
   - If the model or local llama-server is unavailable, report the error rather than silently falling back to another translator.

7. Final check-and-correction pass (required):
   - Run `python "$skillRoot\scripts\subtitle_qa.py" SOURCE.srt OUTPUT.srt --target TARGET --json OUTPUT.qa.json`.
   - Review every finding, especially replacement characters (`�`), private-use OCR glyphs, source text not preserved, English residue, and missing target-script characters.
   - QA is heuristic: manually spot-check meaning, idioms, names, negation, and speaker intent even when it reports zero findings.
   - Correct OCR/source transcription with `python "$skillRoot\scripts\repair_subtitles.py" SOURCE.srt OUTPUT.srt --corrections corrections.json`; the JSON maps 1-based cue numbers to reviewed source text. For translation-only issues, regenerate the affected cue from the corrected source.
   - Run QA again. Do not claim the subtitle is clean while findings remain; report unresolved items and preserve the QA report.

For SUP-specific implementation details, limitations, and parallel OCR settings, read `SUP_GUIDE.md`.

8. Full cue-by-cue semantic proofreading (required before delivery):
   - Compare every translated cue against its source cue; QA findings and spot checks are not a substitute for reviewing the full subtitle.
   - Check meaning in context, especially idioms, slang, abbreviations, wordplay, negation, speaker intent, names, and OCR-sensitive wording. For example, interpret “B and E” as “breaking and entering,” not as the letters B and E.
   - Use neighboring cues to resolve context. Keep established names, titles, brands, and acronyms when appropriate; do not mistake them for untranslated ordinary words.
   - Correct each confirmed translation error in the target-language text while preserving the source text, cue numbering, timestamps, and bilingual order. For OCR/source errors, correct the source separately and regenerate its translation.
   - Re-read every corrected cue against its source, rerun subtitle QA, and recheck cue counts, timestamps, UTF-8 encoding, and bilingual order.
   - Do not claim a full review if every cue was not checked. Report any unreviewed sections or unresolved ambiguities clearly.

9. Project-specific terminology and review tracking:
   - Maintain a temporary glossary for each film or series project, not a universal glossary. A single glossary may cover multiple episodes of the same series when usage is confirmed.
   - Record the source term, category (name, organization, brand, acronym, idiom, etc.), preferred target rendering or intentional source-language form, and a short context note. Mark uncertain entries as unresolved instead of guessing.
   - Build the glossary from recurring source terms and QA findings. Check neighboring cues before deciding whether Latin text is a proper name/acronym to retain or ordinary English that needs translation. Record abbreviations with their expansion and contextual translation; for example, “B and E” means “breaking and entering.”
   - Apply confirmed glossary choices consistently, while allowing context-specific exceptions. Do not treat every QA English-residue warning as an error or dismiss it as a proper name without checking.
   - Perform the full semantic review in manageable cue ranges. Track completed cue ranges and unresolved items so the review covers every cue without relying on memory or sampling.
   - Classify each QA finding as a confirmed translation issue, intentional name/brand/acronym, source/OCR issue, or technical issue. Correct confirmed issues, preserve justified terminology exceptions in the project glossary, then rerun QA and report remaining unresolved items.
