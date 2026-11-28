$ErrorActionPreference = "Stop"

$skillDir = Split-Path -Parent $PSScriptRoot
$translationPython = Join-Path $skillDir ".venv-translate\Scripts\python.exe"
if (-not (Test-Path $translationPython)) {
    throw "Run scripts\setup.ps1 before installing Qwen."
}

$assetDir = Join-Path $skillDir "assets"
$runtimeRoot = Join-Path $assetDir "runtimes"
$runtimeDir = Join-Path $runtimeRoot "llama-cpu"
$gpuRuntimeDir = Join-Path $runtimeRoot "llama-cuda"
$modelDir = Join-Path $assetDir "models\qwen3-8b"
$cacheDir = Join-Path $skillDir ".cache"
$pipCacheDir = Join-Path $cacheDir "pip"
$hfHome = Join-Path $cacheDir "huggingface"
$defaultModelPath = Join-Path $modelDir "Qwen3-8B-Q4_K_M.gguf"
$defaultServerPath = Join-Path $runtimeDir "llama-server.exe"
$defaultGpuServerPath = Join-Path $gpuRuntimeDir "llama-server.exe"
$modelPath = $defaultModelPath
$serverPath = $defaultServerPath
$gpuServerPath = if (Test-Path $defaultGpuServerPath -PathType Leaf) {
    $defaultGpuServerPath
} else {
    $null
}
$env:PIP_CACHE_DIR = $pipCacheDir
$env:HF_HOME = $hfHome
New-Item -ItemType Directory -Force -Path $runtimeDir, $gpuRuntimeDir, $modelDir, $pipCacheDir, $hfHome | Out-Null

$nvidiaSmi = Get-Command "nvidia-smi.exe" -ErrorAction SilentlyContinue
$nvidiaSmiPath = if ($nvidiaSmi) {
    $nvidiaSmi.Source
} else {
    Join-Path $env:ProgramFiles "NVIDIA Corporation\NVSMI\nvidia-smi.exe"
}
$hasNvidiaGpu = $false
if (Test-Path $nvidiaSmiPath -PathType Leaf) {
    try {
        $gpuNames = @(& $nvidiaSmiPath --query-gpu=name --format=csv,noheader 2>$null)
        if ($LASTEXITCODE -eq 0 -and $gpuNames.Count -gt 0) {
            $hasNvidiaGpu = $true
            Write-Host "Detected NVIDIA GPU: $($gpuNames -join ', ')"
        } else {
            Write-Warning "nvidia-smi did not report a usable NVIDIA GPU; CUDA runtime download skipped."
        }
    } catch {
        Write-Warning "Could not query the NVIDIA driver; CUDA runtime download skipped. $($_.Exception.Message)"
    }
} else {
    Write-Host "No NVIDIA driver detected; CUDA runtime download skipped."
}

$architecture = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString().ToLowerInvariant()
$assetArchitecture = if ($architecture -eq "arm64") { "arm64" } else { "x64" }
$needsCpuRuntime = -not (Test-Path $serverPath -PathType Leaf)
$needsGpuRuntime = $hasNvidiaGpu -and -not (Test-Path $defaultGpuServerPath -PathType Leaf)
if ($needsGpuRuntime -and $assetArchitecture -ne "x64") {
    Write-Warning "The official CUDA llama.cpp runtime is only available for Windows x64; CPU fallback will be used."
    $needsGpuRuntime = $false
}

if ($needsCpuRuntime -or $needsGpuRuntime) {
    $releases = Invoke-RestMethod `
        -Uri "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=50" `
        -Headers @{ "User-Agent" = "subtitle-translator-skill" }
    $release = $releases |
        Where-Object {
            $assetNames = @($_.assets | ForEach-Object { $_.name })
            $cpuAssetName = "llama-$($_.tag_name)-bin-win-cpu-$assetArchitecture.zip"
            $gpuAssetName = "llama-$($_.tag_name)-bin-win-cuda-12.4-x64.zip"
            $assetNames -contains $cpuAssetName -and
                (-not $needsGpuRuntime -or $assetNames -contains $gpuAssetName)
        } |
        Select-Object -First 1
    if (-not $release) {
        if ($needsGpuRuntime) {
            throw "No official llama.cpp CPU and CUDA 12.4 release was found for Windows $assetArchitecture."
        }
        throw "No official llama.cpp CPU release was found for Windows $assetArchitecture."
    }

    if ($needsCpuRuntime) {
        $cpuAssetName = "llama-$($release.tag_name)-bin-win-cpu-$assetArchitecture.zip"
        $cpuAsset = $release.assets | Where-Object name -eq $cpuAssetName | Select-Object -First 1
        $cpuArchive = Join-Path $runtimeRoot $cpuAssetName
        try {
            Invoke-WebRequest -Uri $cpuAsset.browser_download_url -OutFile $cpuArchive
            Expand-Archive -LiteralPath $cpuArchive -DestinationPath $runtimeDir -Force
        } finally {
            if (Test-Path $cpuArchive) {
                Remove-Item -LiteralPath $cpuArchive -Force
            }
        }
    }

    if ($needsGpuRuntime) {
        $gpuAssetName = "llama-$($release.tag_name)-bin-win-cuda-12.4-x64.zip"
        $gpuAsset = $release.assets | Where-Object name -eq $gpuAssetName | Select-Object -First 1
        $gpuArchive = Join-Path $runtimeRoot $gpuAssetName
        try {
            Write-Host "Downloading CUDA-enabled llama.cpp runtime for the detected NVIDIA GPU..."
            Invoke-WebRequest -Uri $gpuAsset.browser_download_url -OutFile $gpuArchive
            Expand-Archive -LiteralPath $gpuArchive -DestinationPath $gpuRuntimeDir -Force
        } finally {
            if (Test-Path $gpuArchive) {
                Remove-Item -LiteralPath $gpuArchive -Force
            }
        }
    }
}

if (-not (Test-Path $modelPath -PathType Leaf)) {
    & $translationPython -m pip install "huggingface-hub>=0.25"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install the Hugging Face model downloader."
    }

    & $translationPython (Join-Path $PSScriptRoot "download_qwen_model.py") $modelDir
    if ($LASTEXITCODE -ne 0) {
        throw "Qwen3-8B model download failed."
    }
}

$gpuServerPath = if (Test-Path $defaultGpuServerPath -PathType Leaf) {
    $defaultGpuServerPath
} else {
    $null
}

[Environment]::SetEnvironmentVariable("QWEN3_MODEL", $modelPath, "User")
[Environment]::SetEnvironmentVariable("LLAMA_SERVER_PATH", $serverPath, "User")
[Environment]::SetEnvironmentVariable("LLAMA_SERVER_GPU_PATH", $gpuServerPath, "User")
$env:QWEN3_MODEL = $modelPath
$env:LLAMA_SERVER_PATH = $serverPath
$env:LLAMA_SERVER_GPU_PATH = $gpuServerPath

Write-Host "Qwen model: $modelPath"
Write-Host "CPU fallback server: $serverPath"
if ($gpuServerPath) {
    Write-Host "Preferred GPU server: $gpuServerPath"
} else {
    Write-Host "No CUDA llama-server configured; translations will use the CPU fallback."
}
Write-Host "Open a new terminal for the user environment variables to take effect."
