# ML package — transformer inference (v0.3+)

This folder turns the original Colab GoEmotions experiment into a reproducible training/evaluation package and connects it to the FastAPI runtime.

## What changed from the notebook

The uploaded notebook trained `distilbert-base-uncased` for 28-label multi-label GoEmotions classification using a random 80/20 split, maximum sequence length 128, learning rate `2e-5`, batch size 16, three epochs, and weight decay `0.01`. The epoch-3 notebook output reported micro F1 `0.3650`, micro precision `0.6143`, micro recall `0.2597`, and subset accuracy `0.2410` at a uniform 0.5 threshold. Those values are preserved in `artifacts/notebook_baseline_manifest.json` and are not recomputed or inflated here.

The old trained weight directory itself was not included in the uploaded project. the production rebuild therefore supports both:

1. **Local notebook artifact** — copy/export the trained Hugging Face directory to `ml/artifacts/go_emotion_model_final/`. The backend prefers it automatically when `config.json` exists.
2. **Hub model** — if no local model exists, the runtime can load the configured public GoEmotions model (`SamLowe/roberta-base-go_emotions` by default).
3. **Rules fallback** — only when transformer dependencies/model loading are unavailable and fallback is allowed. The UI/API reports this explicitly so it cannot be mistaken for transformer inference.

## Local backend inference setup

From the project root on Windows:

```powershell
cd backend
venv\Scripts\Activate.ps1
pip install -r requirements-ml.txt
cd ..
.\scripts\prefetch-emotion-model.ps1
```

Then restart FastAPI and generate a playlist. Check `Settings -> Emotion model` or:

```text
GET /api/v1/models/emotion/status
```

A transformer-backed run should report `transformer-local` or `transformer-hub`, not `rules`.

## Retrain the notebook DistilBERT cleanly

The script expects the same combined parquet created by the original notebook (`go_emotions_combined.parquet`).

```powershell
cd ml
python -m pip install -r requirements.txt
python -m pip install -e .
python scripts\train_distilbert.py `
  --input-parquet "C:\path\to\go_emotions_combined.parquet"
```

The model is saved to `ml/artifacts/go_emotion_model_final/`, which the backend detects automatically.

## Evaluate a model

```powershell
python scripts\evaluate_model.py `
  --model artifacts\go_emotion_model_final `
  --input-parquet "C:\path\to\go_emotions_combined.parquet"
```

You can also evaluate the configured RoBERTa hub model by using its model ID instead of a local path.

## Tune per-label thresholds

The runtime starts with explicit 0.5 defaults in `artifacts/emotion_thresholds.json`. They are **not claimed as tuned**. To optimize one threshold per emotion on the held-out split:

```powershell
python scripts\tune_thresholds.py `
  --model artifacts\go_emotion_model_final `
  --input-parquet "C:\path\to\go_emotions_combined.parquet" `
  --output artifacts\emotion_thresholds.json
```

Restart FastAPI after replacing the thresholds file.

## Important evaluation note

The scripts preserve the notebook's random 80/20 split for direct metric continuity. If you later add evaluation using the official GoEmotions split, report it separately instead of comparing the two protocols as if they were identical.
