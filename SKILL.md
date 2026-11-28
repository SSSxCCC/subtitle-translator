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
   - Keep Python environments in `$skillRoot\.venv-ocr` and `$skillRoot\.venv-translate`; model and runtime assets belong under `$skillRoot\assets`, with pip and Hugging Face caches under `$skillRoot\.cache`.
   - Set `$modelPath` to `$skillRoot\assets\models\qwen3-8b\Qwen3-8B-Q4_K_M.gguf`, `$cpuServerPath` to `$skillRoot\assets\runtimes\llama-cpu\llama-server.exe`, and `$gpuServerPath` to `$skillRoot\assets\runtimes\llama-cuda\llama-server.exe` when that GPU runtime exists. Do not reuse model or runtime paths outside the skill directory; the translator defaults to these skill-local paths even when the parent CLI process has stale environment variables.
   - If the model, CPU runtime, or CUDA runtime is missing, run `& "$skillRoot\scripts\install_qwen.ps1"` and wait for it to finish. The installer detects NVIDIA GPUs through the installed driver; on Windows x64, it downloads the CUDA-enabled llama.cpp runtime into the skill directory when an NVIDIA GPU is present. The packaged runtime includes the CUDA libraries, so the CUDA Toolkit does not need to be installed separately. An NVIDIA driver is still required. Without a detectable NVIDIA GPU, the installer skips the CUDA download and uses the CPU runtime.
   - For Qwen translation, pass the resolved model and runtime paths explicitly to avoid relying on environment-variable refresh in an already-running Copilot process:
     `--model "$modelPath" --llama-server "$cpuServerPath"` and, when configured, `--gpu-llama-server "$gpuServerPath"`.
   - The translator checks that the preferred runtime exposes a CUDA device, uses GPU offload when available, and reports a CPU fallback if the GPU runtime/device is unavailable or GPU startup fails. Never force GPU offload on a CPU-only runtime.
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
   - Translate text subtitles with local Qwen: `python "$skillRoot\scripts\subtitle_translate.py" INPUT OUTPUT --source en --target zh`
   - Pass `--model`, `--llama-server` (CPU fallback), and `--gpu-llama-server` (preferred CUDA runtime), or rely on their configured environment variables.
   - OCR a SUP: `python "$skillRoot\scripts\ocr_sup.py" INPUT OUTPUT_OR_DIRECTORY --language en`
   - Translate SUP directly:
     `python "$skillRoot\scripts\translate_sup.py" INPUT OUTPUT_OR_DIRECTORY --source en --target zh`

5. For multilingual or unknown SUP language tags, prefer the SUP filename language token (`eng`, `en`, `zh`, `jpn`) or ask. Never assume `und` means English.

6. Verify:
   - Output file count and cue/event count.
   - Timestamps are unchanged.
   - Output encoding is UTF-8.
   - Bilingual output places target text first and source text second.
   - If GPU inference is unavailable, the same Qwen model may fall back to the configured CPU llama-server and must report that fallback. If both runtimes fail, report the error; never switch to a different translation engine.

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
   - Use neighboring cues and scene context to resolve ambiguous words. Capitalization alone does not make a word a proper name: check its syntax and likely common-noun sense before preserving or transliterating it, especially when it follows an action verb such as “grab,” “get,” “bring,” or “play.”
   - Regression example: in “Why don't you go grab the Checkers? We can liven things up,” “Checkers” means the board game, so translate it naturally as “跳棋,” not as a phonetic name such as “查利斯.” The capital letter is not evidence that it is a person or other proper name.
   - Verify unfamiliar foods, dishes, and culture-specific common nouns by meaning and context; do not substitute a familiar look-alike word based on spelling or sound. If a literal transliteration is unfamiliar to the intended audience, prefer a concise, accurate descriptive rendering while preserving distinctions that matter in context.
   - Regression example: “shawarma” is a grilled-meat dish/wrap, not “沙拉.” In the line “Then get shawarma when we're done,” use the project-approved, audience-friendly rendering (for this project, “烤肉”) rather than the false meaning “沙拉” or an unexplained transliteration such as “沙威玛.” Treat this as a context- and project-specific choice, not a universal glossary entry.
   - Translate politeness markers and discourse particles by their pragmatic function, not mechanically word-for-word. A sentence-final “please” may soften a request or express a plea; render that naturally in the target language instead of leaving an awkward standalone “请.” Regression example: “Sir, I'm gonna need you to speed up. Please.” → “先生，麻烦您快一点，拜托了。”
   - Interpret figurative marketing terms in context. When “brand” describes a person's public image or persona, translate that sense (such as “人设” or “形象”) rather than repeatedly rendering it as a product “品牌.” Regression example: “Your whole thing is that you're low-key. It's a very hard brand to sell.” → “你这人设太低调了，这样可不好推销。”
   - Keep established names, titles, brands, and acronyms when context supports them; for every ambiguous capitalized term that is retained or transliterated, record the contextual evidence in the project glossary. If the meaning remains uncertain, mark it unresolved rather than guessing.
   - Correct each confirmed translation error in the target-language text while preserving the source text, cue numbering, timestamps, and bilingual order. For OCR/source errors, correct the source separately and regenerate its translation.
   - Re-read every corrected cue against its source, rerun subtitle QA, and recheck cue counts, timestamps, UTF-8 encoding, and bilingual order.
   - Do not claim a full review if every cue was not checked. Report any unreviewed sections or unresolved ambiguities clearly.

9. Project-specific terminology and review tracking:
   - Maintain a temporary glossary for each film or series project, not a universal glossary. A single glossary may cover multiple episodes of the same series when usage is confirmed.
   - Record the source term, category (name, organization, brand, acronym, idiom, etc.), preferred target rendering or intentional source-language form, and a short context note. Mark uncertain entries as unresolved instead of guessing.
   - Build the glossary from recurring source terms and QA findings. Check neighboring cues before deciding whether Latin text is a proper name/acronym to retain or ordinary English that needs translation. Record abbreviations with their expansion and contextual translation; for example, “B and E” means “breaking and entering.”
   - Apply confirmed glossary choices consistently, while allowing context-specific exceptions. Do not treat every QA English-residue warning as an error or dismiss it as a proper name without checking.
   - Perform the full semantic review in manageable cue ranges. Track completed cue ranges and unresolved items so the review covers every cue without relying on memory or sampling.
   - Classify each QA finding as a confirmed translation issue (including an ordinary word mistaken for a name), intentional name/brand/acronym, source/OCR issue, or technical issue. Correct confirmed issues, preserve justified terminology exceptions in the project glossary, then rerun QA and report remaining unresolved items.
