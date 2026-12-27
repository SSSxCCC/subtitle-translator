---
name: subtitle-translator
description: Translate subtitles between languages and formats, including PGS/SUP image subtitles. Use when the user asks to translate SRT, ASS, SSA, VTT, SUB, or SUP subtitles, create bilingual subtitles, OCR SUP subtitles, or batch-process subtitle files.
---

# Subtitle Translator

Use this skill for text subtitle translation and PGS/SUP OCR-to-translation workflows.

Translation is performed by the Copilot agent itself, in durable batches written to disk. There is no separate local translation model. Helper scripts handle OCR, QA, source repair, and bilingual merging.

## Workflow

1. Automatically prepare the Windows environment before processing:
   - Resolve the installed skill directory as `$skillRoot`. If Windows or Python is missing, stop and report what is required.
   - If `.venv-ocr\Scripts\python.exe` or `.venv-translate\Scripts\python.exe` under `$skillRoot` is missing, run `& "$skillRoot\scripts\setup.ps1"`. Do not repeat setup when the environments already exist.
   - Resolve interpreters once and use them explicitly for every script call: `$ocrPython = "$skillRoot\.venv-ocr\Scripts\python.exe"` (pgsrip/OCR) and `$utilPython = "$skillRoot\.venv-translate\Scripts\python.exe"` (pysrt-based QA, repair, and bilingual scripts). Never rely on bare `python` having these packages.
   - Keep Python environments under `$skillRoot\.venv-*` and pip cache under `$skillRoot\.cache`.

2. Inspect the input:
   - `.srt`, `.ass`, `.ssa`, `.vtt`, `.sub`, `.mpl2`: the agent translates the text directly (step 5).
   - `.sup`: run `& $ocrPython "$skillRoot\scripts\ocr_sup.py" INPUT OUTPUT_OR_DIRECTORY --language LANG`, then translate the generated SRT with the same batch workflow.
   - Encoding: if the source is not UTF-8 (garbled when read), convert it to a UTF-8 working copy first, e.g. `& $utilPython -c "import sys; open(sys.argv[1],'w',encoding='utf-8').write(open(sys.argv[2],encoding='gbk').read())" WORKING.srt SOURCE.srt`, and translate the working copy.
   - Batch input: process files in sorted order and show one concise result summary.

3. Ask or infer these values:
   - Source language as an IETF code, for example `en`, `zh`, `ja`, or `ko`.
   - Target language as an IETF code.
   - Output format, if explicitly requested.
   - Bilingual? Default to translated-only unless the user asks for dual language.

4. Prepare durable translation state before the first batch (this makes the work resumable across context compaction or interruptions):
   - Create a project glossary file `<output>.glossary.md` next to the output. Scan the source (or its first batches) for recurring names, places, organizations, brands, acronyms, and idioms; record each with category, chosen target rendering, and a short context note. Mark uncertain entries as unresolved.
   - Create a parts directory `<output>.parts\`. Each completed batch is written there as `NNN.srt` (zero-padded, in source order). The set of existing part files is the progress record: translation resumes at the first missing part.

5. Translate in batches (agent-driven, required for every subtitle file):
   - Read `$skillRoot\TRANSLATION_GUIDANCE.md` before the first batch of the session, and re-read it plus the glossary file after any context compaction.
   - Batch size: 150–250 cues per batch. Read that range of source cues, translate every cue, and immediately write the batch to `<output>.parts\NNN.srt` before starting the next batch. Never keep more than one untranslated batch only in context.
   - Preserve cue indices and timestamps exactly as in the source; translate only the text lines. Keep multi-line cue structure.
   - After each batch, append any newly confirmed terms to the glossary file.
   - If interrupted or compacted: list the parts directory, re-read `TRANSLATION_GUIDANCE.md` and the glossary, and continue from the first missing part.
   - When all parts are done, concatenate them in order into the final output file as UTF-8, e.g. `Get-ChildItem "$output.parts\*.srt" | Sort-Object Name | Get-Content -Raw | Set-Content -Encoding utf8 OUTPUT.srt`, then verify the cue count matches the source.

6. Bilingual output (only when requested): after the translated-only file is complete and cue counts match, run:
   `& $utilPython "$skillRoot\scripts\bilingual_merge.py" SOURCE.srt TRANSLATED.srt OUTPUT_BILINGUAL.srt`
   This places target text first and source text second, preserving source timestamps.

7. For multilingual or unknown SUP language tags, prefer the SUP filename language token (`eng`, `en`, `zh`, `jpn`) or ask. Never assume `und` means English.

8. Verify:
   - Output file count and cue/event count match the source.
   - Timestamps are unchanged.
   - Output encoding is UTF-8.
   - Bilingual output places target text first and source text second.

9. Final check-and-correction pass (required):
   - Run `& $utilPython "$skillRoot\scripts\subtitle_qa.py" SOURCE.srt OUTPUT.srt --target TARGET --json OUTPUT.qa.json`.
   - Review every finding, especially replacement characters, private-use OCR glyphs, source text not preserved, English residue, and missing target-script characters.
   - QA is heuristic: manually spot-check meaning, idioms, names, negation, and speaker intent even when it reports zero findings.
   - Correct OCR/source transcription with `& $utilPython "$skillRoot\scripts\repair_subtitles.py" SOURCE.srt OUTPUT.srt --corrections corrections.json`; the JSON maps 1-based cue numbers to reviewed source text. For translation-only issues, re-translate the affected cues from the corrected source.
   - Run QA again. Do not claim the subtitle is clean while findings remain; report unresolved items and preserve the QA report.

10. Full cue-by-cue semantic proofreading (required before delivery):
   - Compare every translated cue against its source cue; QA findings and spot checks are not a substitute for reviewing the full subtitle.
   - Apply the semantic rules and regression examples in `TRANSLATION_GUIDANCE.md` to every cue. Keep shared rules and examples there rather than duplicating them elsewhere.
   - When adding or correcting a semantic rule, update `TRANSLATION_GUIDANCE.md` so first-pass translation and final review stay aligned. Use neighboring cues and scene context to resolve ambiguity; flag unresolved meaning rather than guessing.
   - Correct each confirmed translation error while preserving cue numbering, timestamps, and bilingual order. For OCR/source errors, correct the source separately and re-translate the affected cues.
   - Re-read every corrected cue against its source, rerun subtitle QA, and recheck cue counts, timestamps, UTF-8 encoding, and bilingual order.
   - Do not claim a full review if every cue was not checked. Report any unreviewed sections or unresolved ambiguities clearly.

11. Project-specific terminology and review tracking:
   - The glossary from step 4 is per film or series, not universal. A single glossary may cover multiple episodes of the same series when usage is confirmed. Persist it to the glossary file, not just context.
   - Build the glossary from recurring source terms and QA findings. Check neighboring cues before deciding whether Latin text is a proper name/acronym to retain or ordinary English that needs translation. Record abbreviations with their expansion and contextual translation.
   - Apply confirmed glossary choices consistently, while allowing context-specific exceptions. Do not treat every QA English-residue warning as an error or dismiss it as a proper name without checking.
   - Perform the full semantic review in manageable cue ranges. Track completed cue ranges and unresolved items in the glossary/progress notes so the review covers every cue without relying on memory or sampling.
   - Classify each QA finding as a confirmed translation issue (including an ordinary word mistaken for a name), intentional name/brand/acronym, source/OCR issue, or technical issue. Correct confirmed issues, preserve justified terminology exceptions in the project glossary, then rerun QA and report remaining unresolved items.

For SUP-specific implementation details, limitations, and parallel OCR settings, read `SUP_GUIDE.md`.