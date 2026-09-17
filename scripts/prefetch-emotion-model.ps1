$ErrorActionPreference = "Stop"
$Root = Resolve-Path "$PSScriptRoot\.."
$Python = "$Root\backend\venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "backend\venv was not found. Run scripts\setup-backend.ps1 first."
}

Set-Location "$Root\backend"

Write-Host "Checking transformer dependencies..." -ForegroundColor Cyan
& $Python -c "import torch, transformers; print('torch', torch.__version__); print('transformers', transformers.__version__)"
if ($LASTEXITCODE -ne 0) {
    throw "Transformer dependencies are missing. Run scripts\setup-ml.ps1 first."
}

Write-Host "Prefetching configured emotion model. The first download can be large..." -ForegroundColor Cyan
& $Python -c "from app.ml.emotion_models import TransformerEmotionModel; from app.core.config import settings; m=TransformerEmotionModel(model_name=settings.emotion_model_name, local_path=settings.emotion_model_local_path, thresholds_path=settings.emotion_thresholds_path, device=settings.emotion_model_device, max_length=settings.emotion_model_max_length); print(m.predict('I feel sad but hopeful today')); print(m.status())"
if ($LASTEXITCODE -ne 0) {
    throw "Emotion model prefetch/inference failed. Check internet access and backend/.env model settings."
}

Set-Location $Root
Write-Host "Emotion transformer is ready." -ForegroundColor Green
