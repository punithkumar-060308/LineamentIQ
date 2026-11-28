$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$VenvPy = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { $VenvPy = "python" }

if (-not (Test-Path (Join-Path $RootDir "frontend\dist\index.html"))) {
  Write-Host "[LineamentIQ] Building frontend..."
  Push-Location (Join-Path $RootDir "frontend")
  npm run build
  Pop-Location
}

Write-Host "[LineamentIQ] Launching LineamentIQ in Guided Demo Mode (?demo=true)..."
& $VenvPy (Join-Path $RootDir "run.py") --demo
