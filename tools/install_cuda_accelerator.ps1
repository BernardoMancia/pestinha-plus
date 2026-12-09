param(
    [string]$TargetDir = "$env:LOCALAPPDATA\PestinhaPlus\cuda_runtime",
    [string]$PythonExe = ""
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

Write-Host "[Pestinha+ v5.0.0] Instalador do Acelerador Modular CUDA + Voz Neural + Whisper" -ForegroundColor Cyan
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

if ($hasNv) {
    Write-Host "Instalando NVIDIA CUDA NVRTC 12 (motor nativo RTX/Blackwell compatível com Smart App Control)..." -ForegroundColor Cyan
    & $PythonExe -m pip install --upgrade --target $TargetDir nvidia-cuda-nvrtc-cu12 nvidia-cuda-runtime-cu12
}

Write-Host "Instalando Piper TTS Neural, edge-tts e faster-whisper..." -ForegroundColor Cyan
& $PythonExe -m pip install --upgrade --target $TargetDir piper-tts edge-tts faster-whisper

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
