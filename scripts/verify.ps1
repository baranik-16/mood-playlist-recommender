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
    Write-Host "`n[1/9] Backend + ML syntax check" -ForegroundColor Cyan
    Set-Location "$Root\backend"

    if (-not (Test-Path ".\venv\Scripts\python.exe")) {
        throw "Backend venv not found. Run scripts\setup-backend.ps1 first."
    }

    & .\venv\Scripts\python.exe -m compileall -q app scripts tests "$Root\ml\scripts" "$Root\ml\src"
    Assert-Success "Backend + ML syntax check"

    Write-Host "`n[2/9] Database migration check" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe scripts\migrate.py
    Assert-Success "Database migration check"

    Write-Host "`n[3/9] Backend tests" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe -m pytest -q
    Assert-Success "Backend tests"

    Write-Host "`n[4/9] Recommender offline constraint, diversity & latency evaluation" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe scripts\evaluate_offline_recommender.py
    Assert-Success "Recommender offline evaluation"

    Write-Host "`n[5/9] Personalization sanity evaluation" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe scripts\evaluate_personalization.py
    Assert-Success "Personalization sanity evaluation"

    Write-Host "`n[6/9] ML dependency status" -ForegroundColor Cyan
    & .\venv\Scripts\python.exe -c "import torch, transformers; print('Transformer runtime installed:', torch.__version__, transformers.__version__)"
    Assert-Success "Transformer dependency check"

    Write-Host "`n[7/9] Frontend lint" -ForegroundColor Cyan
    Set-Location "$Root\frontend"

    if (-not (Test-Path ".\node_modules")) {
        throw "frontend/node_modules not found. Run npm install in the frontend folder first."
    }

    npm run lint
    Assert-Success "Frontend lint"

    Write-Host "`n[8/9] Frontend TypeScript typecheck" -ForegroundColor Cyan
    npx tsc --noEmit
    Assert-Success "Frontend TypeScript typecheck"

    Write-Host "`n[9/9] Frontend production build" -ForegroundColor Cyan
    npm run build
    Assert-Success "Frontend production build"

    Write-Host "`nAll local verification checks passed." -ForegroundColor Green
}
finally {
    Set-Location $Root
}
