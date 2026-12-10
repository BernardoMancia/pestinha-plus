param(
    [string]$TargetDir = "$env:LOCALAPPDATA\PestinhaPlus\cuda_runtime",
    [string]$PythonExe = "",
    [switch]$Force
)

$ErrorActionPreference = "Stop"

if (-not $PythonExe) {
    $venvPy = Join-Path $PSScriptRoot "..\pc\.venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        $PythonExe = (Resolve-Path $venvPy).Path
    } else {
        $PythonExe = (Get-Command python -ErrorAction Stop).Source
    }
}

$verFile = Join-Path $PSScriptRoot "..\VERSION"
$appVer = if (Test-Path $verFile) { (Get-Content -Path $verFile -Raw).Trim() } else { "5.1.3" }
Write-Host "[Pestinha+ v$appVer] Instalador do Acelerador Modular CUDA + Voz Neural + Whisper" -ForegroundColor Cyan
Write-Host "Python: $PythonExe"
Write-Host "Pasta destino: $TargetDir"

New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
$VoiceDir = Join-Path (Split-Path $TargetDir -Parent) "voices"
New-Item -ItemType Directory -Force -Path $VoiceDir | Out-Null

$hasNv = $false
try {
    $smi = & nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>$null
    if ($LASTEXITCODE -eq 0 -and $smi) {
        Write-Host "GPU NVIDIA detectada: $smi" -ForegroundColor Green
        $hasNv = $true
    }
} catch {
    Write-Host "Nenhuma GPU NVIDIA detectada — instalando apenas Voz Neural e Whisper." -ForegroundColor Yellow
}

$nvrtcInstalled = (Test-Path (Join-Path $TargetDir "nvidia\cuda_nvrtc\bin\nvrtc64_120_0.dll"))
$audioInstalled = $false
try {
    & $PythonExe -c "import sys; sys.path.insert(0, r'$TargetDir'); import onnxruntime, edge_tts, faster_whisper, piper_tts" 2>$null
    if ($LASTEXITCODE -eq 0) { $audioInstalled = $true }
} catch {
    $audioInstalled = $false
}
if (-not $audioInstalled) {
    try {
        & $PythonExe -c "import sys; sys.path.insert(0, r'$TargetDir'); import onnxruntime, edge_tts, faster_whisper, piper" 2>$null
        if ($LASTEXITCODE -eq 0) { $audioInstalled = $true }
    } catch {
        $audioInstalled = $false
    }
}

$needInstall = ($hasNv -and ($Force -or -not $nvrtcInstalled)) -or ($Force -or -not $audioInstalled)
if ($needInstall) {
    $runningPets = @(Get-Process -Name "PestinhaPlus*", "pythonw" -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*pestinha*" -or $_.ProcessName -like "PestinhaPlus*" })
    if ($runningPets.Count -gt 0 -and ($nvrtcInstalled -or $audioInstalled)) {
        Write-Host "Aviso: o Pestinha+ está aberto usando DLLs de $TargetDir. Feche o Pestinha+ antes de reinstalar com -Force." -ForegroundColor Yellow
        $needInstall = $false
    }
}

if ($hasNv) {
    if ($nvrtcInstalled -and -not $Force) {
        Write-Host "[OK] NVIDIA CUDA NVRTC 12 já instalado e pronto em $TargetDir (pulando reinstalação)." -ForegroundColor Green
    } elseif ($needInstall) {
        Write-Host "Instalando NVIDIA CUDA NVRTC 12 (motor nativo RTX/Blackwell compatível com Smart App Control)..." -ForegroundColor Cyan
        & $PythonExe -m pip install --upgrade --target $TargetDir nvidia-cuda-nvrtc-cu12 nvidia-cuda-runtime-cu12
    }
}

if ($audioInstalled -and -not $Force) {
    Write-Host "[OK] Piper TTS Neural, edge-tts e faster-whisper já instalados em $TargetDir (pulando reinstalação)." -ForegroundColor Green
} elseif ($needInstall) {
    Write-Host "Instalando Piper TTS Neural, edge-tts e faster-whisper..." -ForegroundColor Cyan
    & $PythonExe -m pip install --upgrade --target $TargetDir piper-tts edge-tts faster-whisper
}

$voiceOnnx = Join-Path $VoiceDir "pt_BR-faber-medium.onnx"
$voiceJson = Join-Path $VoiceDir "pt_BR-faber-medium.onnx.json"
if (-not (Test-Path $voiceOnnx)) {
    Write-Host "Baixando voz neural PT-BR offline (pt_BR-faber-medium)..." -ForegroundColor Cyan
    try {
        Invoke-WebRequest -Uri "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx" -OutFile $voiceOnnx -UseBasicParsing
        Invoke-WebRequest -Uri "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx.json" -OutFile $voiceJson -UseBasicParsing
        Write-Host "Voz PT-BR Piper salva em $VoiceDir" -ForegroundColor Green
    } catch {
        Write-Host "Aviso: não foi possível baixar o modelo Piper agora ($($_.Exception.Message)). O fallback SAPI5 Maria continuará ativo." -ForegroundColor Yellow
    }
}

Write-Host "Executando autoteste de telemetria..." -ForegroundColor Cyan
& $PythonExe -c "import sys; sys.path.insert(0, r'$TargetDir'); sys.path.insert(0, r'$(Resolve-Path (Join-Path $PSScriptRoot '..\pc'))'); from pestinha.plataforma.cuda_loader import probe_cuda_backend; print(probe_cuda_backend())"
Write-Host "Concluído!" -ForegroundColor Green
