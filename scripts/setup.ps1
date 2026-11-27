$ErrorActionPreference = "Stop"

$skillDir = Split-Path -Parent $PSScriptRoot
$ocrVenv = Join-Path $skillDir ".venv-ocr"
$translationVenv = Join-Path $skillDir ".venv-translate"

python -m venv $ocrVenv
$ocrPython = Join-Path $ocrVenv "Scripts\python.exe"
& $ocrPython -m pip install --upgrade pip
& $ocrPython -m pip install -r (Join-Path $skillDir "requirements-ocr.txt")

python -m venv $translationVenv
$translationPython = Join-Path $translationVenv "Scripts\python.exe"
& $translationPython -m pip install --upgrade pip
& $translationPython -m pip install -r (Join-Path $skillDir "requirements-translate.txt")
& $translationPython -m spacy download xx_sent_ud_sm

Write-Host "OCR and translation virtual environments installed."
