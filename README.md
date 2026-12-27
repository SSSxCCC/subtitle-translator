# Subtitle Translator Skill

Windows-only GitHub Copilot CLI subtitle translation skill.

## Install on another device

Clone directly into the personal Copilot skills directory:

```powershell
git clone https://github.com/SSSxCCC/subtitle-translator.git "$HOME\.copilot\skills\subtitle-translator"
```

Python environments and package caches are stored inside this skill folder: `.venv-ocr`, `.venv-translate`, and `.cache`. Run `scripts\setup.ps1` from this folder to install dependencies. Translation itself is performed by the Copilot agent (no separate local model); the scripts provide OCR (`ocr_sup.py`), QA (`subtitle_qa.py`), source repair (`repair_subtitles.py`), part concatenation (`concat_parts.py`), bilingual merging (`bilingual_merge.py`), and delivery verification (`check_delivery.py`).

The cloned folder is the active skill and its Git working tree. To sync later:

```powershell
Set-Location "$HOME\.copilot\skills\subtitle-translator"
git pull
```

Local Python environments and caches are intentionally excluded from Git.
