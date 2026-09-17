$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\backend"
python -m venv venv
& .\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Set-Location "$PSScriptRoot\.."
Write-Host "Backend base dependencies are ready." -ForegroundColor Green
Write-Host "For real transformer inference, next run: .\scripts\setup-ml.ps1 from the project root." -ForegroundColor Cyan
Write-Host "For the large recommendation catalogue, run: .\scripts\setup-catalog.ps1 from the project root." -ForegroundColor Cyan
Write-Host "Backend server: uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
