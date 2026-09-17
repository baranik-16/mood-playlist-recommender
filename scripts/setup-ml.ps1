$ErrorActionPreference = "Stop"
$Root = Resolve-Path "$PSScriptRoot\.."
$Python = "$Root\backend\venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "backend\venv does not exist. Run scripts\setup-backend.ps1 first."
}

Set-Location "$Root\backend"
& $Python -m pip install -r requirements-ml.txt
if ($LASTEXITCODE -ne 0) {
    throw "ML dependency installation failed."
}

Set-Location $Root
& "$Root\scripts\prefetch-emotion-model.ps1"
