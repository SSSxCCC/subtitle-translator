$ErrorActionPreference = "Stop"

$skillDir = Split-Path -Parent $PSScriptRoot
$ocrVenv = Join-Path $skillDir ".venv-ocr"
$translationVenv = Join-Path $skillDir ".venv-translate"
$cacheDir = Join-Path $skillDir ".cache"
$env:PIP_CACHE_DIR = Join-Path $cacheDir "pip"
$env:HF_HOME = Join-Path $cacheDir "huggingface"
New-Item -ItemType Directory -Force -Path $env:PIP_CACHE_DIR, $env:HF_HOME | Out-Null

python -m venv $ocrVenv
$ocrPython = Join-Path $ocrVenv "Scripts\python.exe"
& $ocrPython -m pip install --upgrade pip
& $ocrPython -m pip install -r (Join-Path $skillDir "requirements-ocr.txt")

python -m venv $translationVenv
$translationPython = Join-Path $translationVenv "Scripts\python.exe"
& $translationPython -m pip install --upgrade pip
& $translationPython -m pip install -r (Join-Path $skillDir "requirements-translate.txt")

Write-Host "OCR and translation virtual environments installed."
