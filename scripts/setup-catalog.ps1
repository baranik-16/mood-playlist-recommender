param(
    [string]$DatasetPath = "",
    [ValidateSet("multilingual", "notebook")]
    [string]$Source = "multilingual"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $ProjectRoot "backend"
$Python = Join-Path $Backend "venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Backend virtual environment was not found. Run .\scripts\setup-backend.ps1 first."
}

Write-Host "Installing one-time catalogue builder dependency..."
& $Python -m pip install -r (Join-Path $Backend "requirements-catalog.txt")

$Builder = Join-Path $Backend "scripts\build_catalog.py"
if ($DatasetPath) {
    Write-Host "Building catalogue from local dataset: $DatasetPath"
    & $Python $Builder --dataset $DatasetPath --import-db
} else {
    if ($Source -eq "multilingual") {
        Write-Host "Downloading the multilingual 60k-track Kaggle catalogue (English/Tamil/Telugu/Hindi + audio features)..."
    } else {
        Write-Host "Downloading the Spotify-tracks dataset used by the original notebook..."
    }
    & $Python $Builder --download --source $Source --import-db
}

Write-Host "Catalogue setup complete. Restart FastAPI so the status card refreshes." -ForegroundColor Green
