# Machine Learning & Emotion Modelling

## 1. Deployed Inference Architecture

The application performs **28-label GoEmotions classification** and maps probabilities onto continuous **2D Valence–Arousal coordinates**.

Runtime resolution order (`EMOTION_MODEL_BACKEND=auto`):

1. **`transformer-local`**: Locally exported fine-tuned checkpoint at `ml/artifacts/go_emotion_model_final/` (if `config.json` exists).
2. **`transformer-hub`**: Public Hugging Face GoEmotions transformer **`SamLowe/roberta-base-go_emotions`** (checks local Hugging Face cache first for fast offline/container startup, downloads on first run when online).
3. **`rules`**: Deterministic lexicon fallback (`RuleEmotionModel`) used **only** when transformer inference fails and `EMOTION_ALLOW_RULE_FALLBACK=true`. It is always explicitly reported via `active_backend: "rules"` and `using_fallback: true` in both `/api/v1/models/emotion/status` and the UI.

Currently deployed model (no local checkpoint bundled in Git): **`SamLowe/roberta-base-go_emotions`** (`active_backend: "transformer-hub"`, `loaded: true`, `using_fallback: false`).

## 2. Continuous Valence/Arousal Mapping & Mood Transitions

Rather than collapsing 28 nuanced emotions into 4 discrete buckets, every active emotion probability $p_i$ contributes a weighted coordinate using domain-grounded valence/arousal priors $(v_i, a_i) \in [0, 1]^2$:

$$
v_{\text{source}} = \frac{\sum_i p_i v_i}{\sum_i p_i}, \qquad a_{\text{source}} = \frac{\sum_i p_i a_i}{\sum_i p_i}
$$

The user's **transition intent** (`match`, `calm`, `uplift`, `energize`, `focus`, `surprise`) and **listening context** (`general`, `studying`, `working`, `gym`, `driving`, `walking`, `relaxing`, `party`, `sleeping`, `commute`) then transform $(v_{\text{source}}, a_{\text{source}})$ into a target mood coordinate $(v_{\text{target}}, a_{\text{target}})$ while preserving source continuity in the ranker.

## 3. Thresholding Policy (Honest Accounting)

`ml/artifacts/emotion_thresholds.json` currently uses **uniform `0.5` thresholds** (`source: "default-uniform-thresholds"`). We explicitly do **not** claim per-label tuned thresholds until `ml/scripts/tune_thresholds.py` is executed against a held-out validation split.

### Leakage-Free Threshold Tuning & Evaluation Workflow

To prevent test-set leakage, `ml/src/mood_ml/data.py` implements a 3-way split (`split_goemotions_train_val_test`: 70% train / 10% validation / 20% test) as well as official Hugging Face `google-research-datasets/go_emotions` (`simplified`) `validation` and `test` splits:

```powershell
# 1. Tune thresholds strictly on the validation split (never test!)
python ml/scripts/tune_thresholds.py \
  --model SamLowe/roberta-base-go_emotions \
  --hf-dataset \
  --objective per_label_f1 \
  --output ml/artifacts/emotion_thresholds.json

# 2. Evaluate uniform 0.5 vs tuned thresholds on the untouched test split
python ml/scripts/evaluate_model.py \
  --model SamLowe/roberta-base-go_emotions \
  --hf-dataset \
  --thresholds-file ml/artifacts/emotion_thresholds.json \
  --output ml/artifacts/roberta_test_evaluation.json
```

`ml/scripts/evaluate_model.py` reports `micro_f1`, `macro_f1`, `micro_precision`, `micro_recall`, `subset_accuracy`, and per-label `precision`, `recall`, `f1`, and `support`.

## 4. Historical Notebook Experiments & Leakage Correction

The project originated from `notebooks/PROJCPBCSE209L.ipynb` (~102 cells). Historical results are recorded strictly as historical baselines in `ml/artifacts/notebook_baseline_manifest.json` and are **never** misrepresented as live deployed-model metrics:

| Historical Experiment | Dataset | Metric | Notes |
| --- | --- | --- | --- |
| TF-IDF + Logistic Regression | Sentiment140 | Accuracy ≈ **79.51%** | Binary sentiment baseline |
| GloVe + 1D CNN | Sentiment140 | Accuracy ≈ **79.51%** | Deep sequence baseline |
| TF-IDF Multi-label Baseline | GoEmotions (28 labels) | Micro F1 ≈ **0.2216** | Lexical baseline |
| DistilBERT (`distilbert-base-uncased`, 3 epochs, 168,980 train / 42,245 test, threshold 0.5) | GoEmotions (28 labels) | Micro F1 **0.3650**, Precision **0.6143**, Recall **0.2597**, Subset Acc **0.2410** | Historical Colab run; trained weights were not bundled |
| Corrected Audio Mood Classifier (Random Forest, **non-leaky**) | Kaggle Spotify Audio | Accuracy **~68%**, Weighted F1 **~0.68** | Re-evaluated after removing target leakage |
| Corrected GMM-labelled RF (**non-leaky**) | Kaggle Spotify Audio | Accuracy **~69%**, Weighted F1 **~0.68** | GMM silhouette score ≈ **0.0596** (weak cluster separation) |

### Scientific Integrity Note on Target Leakage

Early notebook audio-mood experiments reported **99–100% accuracy** because mood class labels were derived deterministically from audio features (`valence`, `energy`) that were subsequently passed back into the classifier as input features. That constituted **direct target leakage** and is explicitly rejected throughout this codebase and documentation. Discovering both this leakage and the weak GMM clustering silhouette (`0.0596`) motivated our shift to continuous valence/arousal retrieval and hybrid ranking.
