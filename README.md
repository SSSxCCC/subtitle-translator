# Subtitle Translator Skill

Windows-only GitHub Copilot CLI subtitle translation skill.

## Install on another device

Clone directly into the personal Copilot skills directory:

```powershell
git clone https://github.com/SSSxCCC/subtitle-translator.git "$HOME\.copilot\skills\subtitle-translator"
```

On first use, the skill checks prerequisites and automatically installs missing dependencies and the local Qwen model. It reuses valid `QWEN3_MODEL` and `LLAMA_SERVER_PATH` user environment paths; otherwise, the first model download is about 2.5 GB and goes under `%LOCALAPPDATA%`. To install everything ahead of time, run `scripts\setup.ps1` and `scripts\install_qwen.ps1` from this folder.

The cloned folder is the active skill and its Git working tree. To sync later:

```powershell
Set-Location "$HOME\.copilot\skills\subtitle-translator"
git pull
```

Local Python environments and downloaded models are intentionally excluded from Git.
