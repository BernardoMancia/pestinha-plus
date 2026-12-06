param(
    [string]$OutDir = "",
    [switch]$SkipChecks
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PcDir = Join-Path $RepoRoot "pc"
$PythonExe = Join-Path $PcDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

$Version = (Get-Content -Raw (Join-Path $RepoRoot "VERSION")).Trim()
if (-not $Version) {
    throw "VERSION file is empty."
}

if (-not $OutDir) {
    $OutDir = Join-Path (Resolve-Path (Join-Path $RepoRoot "..")).Path "releases"
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

if (-not $SkipChecks) {
    & $PythonExe (Join-Path $RepoRoot "tools\sync_shared_core.py") --check
    if ($LASTEXITCODE -ne 0) {
        throw "Shared core drift detected. Run tools/sync_shared_core.py first."
    }
}

$SpecFile = Join-Path $PcDir "PestinhaPlus.spec"
$DistDir = Join-Path $PcDir "dist"
$WorkDir = Join-Path $PcDir "build\pyinstaller"

Push-Location $PcDir
try {
    & $PythonExe -m PyInstaller --noconfirm --clean --distpath $DistDir --workpath $WorkDir $SpecFile
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build failed with exit code $LASTEXITCODE"
    }
} finally {
    Pop-Location
}

$BuiltExe = Join-Path $DistDir ("PestinhaPlus_v{0}.exe" -f $Version)
if (-not (Test-Path $BuiltExe)) {
    throw "Expected EXE not found: $BuiltExe"
}

$DestExe = Join-Path $OutDir ("PestinhaPlus_v{0}.exe" -f $Version)
Copy-Item -Force $BuiltExe $DestExe

& $PythonExe -c "import sys; from PyInstaller.archive.readers import CArchiveReader; r = CArchiveReader(sys.argv[1]); names = {n.replace(chr(92), '/') for n in r.toc.keys()}; req = ['VERSION', 'assets/art/pets-hd.png', 'assets/art/presidente-hd.png', 'assets/comum/pestinha.ico', 'pets/bryan.json', 'pets/jorge.json', 'pets/mimir.json', 'pets/luna.json', 'pets/lula.json']; missing = [k for k in req if k not in names]; print('ARCHIVE_ENTRIES=', len(names), 'MISSING=', missing); sys.exit(1 if missing else 0)" $DestExe
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller archive verification failed!"
}

$Hash = (Get-FileHash -Algorithm SHA256 $DestExe).Hash.ToLower()
Write-Output ("BUILD_OK={0}" -f $DestExe)
Write-Output ("SHA256={0}" -f $Hash)
