$ErrorActionPreference = "Stop"
$Root = Resolve-Path "$PSScriptRoot\.."

function Assert-Success {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Step
    )

    if ($LASTEXITCODE -ne 0) {
        throw "$Step failed with exit code $LASTEXITCODE."
    }
}

try {
    Write-Host "`n[1/7] Backend + ML syntax check" -ForegroundColor Cyan
    Set-Location "$Root\backend"

    if (-not (Test-Path ".\venv\Scripts\python.exe")) {
        throw "Backend venv not found. Run scripts\setup-backend.ps1 first."
    }

    & .\venv\Scripts\python.exe -m compileall -q app scripts tests "$Root\ml\scripts" "$Root\ml\src"
    Assert-Success "Backend + ML syntax check"

    Write-Host "`n[2/7] Backend tests" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe -m pytest -q
    Assert-Success "Backend tests"

    Write-Host "`n[3/7] Recommendation catalogue sanity evaluation" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe scripts\evaluate_recommender.py
    Assert-Success "Recommendation catalogue sanity evaluation"

    Write-Host "`n[4/7] Personalization sanity evaluation" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe scripts\evaluate_personalization.py
    Assert-Success "Personalization sanity evaluation"

    Write-Host "`n[5/7] ML dependency status" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe -c "import torch, transformers; print('Transformer runtime installed:', torch.__version__, transformers.__version__)"
    Assert-Success "Transformer dependency check"

    Write-Host "`n[6/7] Frontend lint" -ForegroundColor Cyan
    Set-Location "$Root\frontend"

    if (-not (Test-Path ".\node_modules")) {
        throw "frontend/node_modules not found. Run npm install in the frontend folder first."
    }

    npm run lint
    Assert-Success "Frontend lint"

    Write-Host "`n[7/7] Frontend production build" -ForegroundColor Cyan
    npm run build
    Assert-Success "Frontend production build"

    Write-Host "`nAll local verification checks passed." -ForegroundColor Green
}
finally {
    Set-Location $Root
}
