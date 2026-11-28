# Subtitle Translator Skill

Windows-only GitHub Copilot CLI subtitle translation skill.

## Install on another device

Clone directly into the personal Copilot skills directory:

```powershell
git clone https://github.com/SSSxCCC/subtitle-translator.git "$HOME\.copilot\skills\subtitle-translator"
```

Python environments, package caches, models, and runtimes are stored inside this skill folder: `.venv-ocr`, `.venv-translate`, `.cache`, and `assets`. Run `scripts\setup.ps1` and `scripts\install_qwen.ps1` from this folder to install dependencies and the default Qwen3-8B Q4 model. The installer detects NVIDIA GPUs through the installed driver and downloads a CUDA-enabled llama.cpp runtime to `assets\runtimes\llama-cuda` on Windows x64 when one is present; its CUDA libraries are bundled, but an NVIDIA driver is still required. Translation prefers this GPU runtime and falls back to the CPU runtime at `assets\runtimes\llama-cpu` only when no usable GPU runtime/device is available.

The cloned folder is the active skill and its Git working tree. To sync later:

```powershell
Set-Location "$HOME\.copilot\skills\subtitle-translator"
git pull
```

Local Python environments and downloaded models are intentionally excluded from Git.
