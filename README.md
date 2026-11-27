# Subtitle Translator Skill

Windows-only GitHub Copilot CLI subtitle translation skill.

## Install on another device

Clone directly into the personal Copilot skills directory:

```powershell
git clone https://github.com/SSSxCCC/subtitle-translator.git "$HOME\.copilot\skills\subtitle-translator"
powershell -ExecutionPolicy Bypass -File "$HOME\.copilot\skills\subtitle-translator\scripts\setup.ps1"
powershell -ExecutionPolicy Bypass -File "$HOME\.copilot\skills\subtitle-translator\scripts\install_qwen.ps1"
```

The cloned folder is the active skill and its Git working tree. To sync later:

```powershell
Set-Location "$HOME\.copilot\skills\subtitle-translator"
git pull
```

Local Python environments and downloaded models are intentionally excluded from Git.
