$ErrorActionPreference = "Stop"

$skillDir = Split-Path -Parent $PSScriptRoot
$translationPython = Join-Path $skillDir ".venv-translate\Scripts\python.exe"
if (-not (Test-Path $translationPython)) {
    throw "Run scripts\setup.ps1 before installing Qwen."
}

$configuredModel = $env:QWEN3_MODEL
if (-not $configuredModel) {
    $configuredModel = [Environment]::GetEnvironmentVariable("QWEN3_MODEL", "User")
}
$configuredServer = $env:LLAMA_SERVER_PATH
if (-not $configuredServer) {
    $configuredServer = [Environment]::GetEnvironmentVariable("LLAMA_SERVER_PATH", "User")
}

$installDir = Join-Path $env:LOCALAPPDATA "subtitle-translator\qwen3"
$runtimeDir = Join-Path $installDir "llama.cpp"
$modelDir = Join-Path $installDir "models"
$defaultModelPath = Join-Path $modelDir "Qwen3-4B-Q4_K_M.gguf"
$defaultServerPath = Join-Path $runtimeDir "llama-server.exe"
$modelPath = if ($configuredModel -and (Test-Path $configuredModel -PathType Leaf)) {
    $configuredModel
} else {
    $defaultModelPath
}
$serverPath = if ($configuredServer -and (Test-Path $configuredServer -PathType Leaf)) {
    $configuredServer
} else {
    $defaultServerPath
}
New-Item -ItemType Directory -Force -Path $runtimeDir, $modelDir | Out-Null

if (-not (Test-Path $serverPath -PathType Leaf)) {
    $architecture = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString().ToLowerInvariant()
    $assetArchitecture = if ($architecture -eq "arm64") { "arm64" } else { "x64" }
    $releases = Invoke-RestMethod `
        -Uri "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=50" `
        -Headers @{ "User-Agent" = "subtitle-translator-skill" }
    $release = $releases |
        Where-Object { $_.assets.name -contains "llama-$($_.tag_name)-bin-win-cpu-$assetArchitecture.zip" } |
        Select-Object -First 1
    if (-not $release) {
        throw "No official llama.cpp CPU release was found for Windows $assetArchitecture."
    }

    $assetName = "llama-$($release.tag_name)-bin-win-cpu-$assetArchitecture.zip"
    $asset = $release.assets | Where-Object name -eq $assetName | Select-Object -First 1
    $archive = Join-Path $installDir $assetName
    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $runtimeDir -Force
    Remove-Item -LiteralPath $archive -Force
}

if (-not (Test-Path $modelPath -PathType Leaf)) {
    & $translationPython -m pip install "huggingface-hub>=0.25"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install the Hugging Face model downloader."
    }

    & $translationPython (Join-Path $PSScriptRoot "download_qwen_model.py") $modelDir
    if ($LASTEXITCODE -ne 0) {
        throw "Qwen3-4B model download failed."
    }
}

[Environment]::SetEnvironmentVariable("QWEN3_MODEL", $modelPath, "User")
[Environment]::SetEnvironmentVariable("LLAMA_SERVER_PATH", $serverPath, "User")
$env:QWEN3_MODEL = $modelPath
$env:LLAMA_SERVER_PATH = $serverPath

Write-Host "Qwen model: $modelPath"
Write-Host "llama.cpp server: $serverPath"
Write-Host "Open a new terminal for the user environment variables to take effect."
