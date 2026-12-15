# Final-Year Project Technical Report & Viva Summary

## 1. Problem Statement & Motivation

Conventional music streaming recommenders rely primarily on historical listening logs and genre/artist similarity. They struggle when a listener wants music aligned to an **immediate, nuanced emotional state**—or when they want music to **intentionally shift their mood** (e.g., calming down from anxiety, focusing for study, or energizing for a gym workout) across **multilingual catalogues** (English, Tamil, Telugu, Hindi).

This project implements an end-to-end **AI-Powered Mood-Based Music Recommendation Platform** that translates free-form natural-language mood descriptions into continuous valence/arousal mood coordinates, applies intentional mood transitions and listening contexts, retrieves and ranks tracks from a 55,132-track multilingual catalogue, adapts gradually through first-party user feedback, explains every recommendation transparently, and exports playlists to Spotify via OAuth.

---

## 2. Dataset History & NLP Modelling Evolution

The project began in a 102-cell exploratory Google Colab notebook (`notebooks/PROJCPBCSE209L.ipynb`) comparing classical NLP, CNNs, transformers, and audio clustering/classification:

1. **Sentiment140 (Binary Sentiment Baselines):**
   - TF-IDF + Logistic Regression: **~79.51% accuracy**
   - GloVe + 1D CNN: **~79.51% accuracy**
   - *Limitation:* Binary positive/negative polarity cannot distinguish high-arousal anger from low-arousal sadness or calm relief from intense excitement.
2. **GoEmotions (28-Label Fine-Grained Emotion Classification):**
   - TF-IDF + Logistic Regression baseline: **Micro F1 ≈ 0.2216**
   - DistilBERT (`distilbert-base-uncased`, 168,980 train / 42,245 test, 3 epochs, LR `2e-5`, max length 128, threshold `0.5`): **Micro F1 = 0.3650**, Precision = `0.6143`, Recall = `0.2597`, Subset Accuracy = `0.2410`.
3. **Production Emotion Model Selection:**
   - Because the original Colab checkpoint weights were not exported into the repository, the modern platform supports a local fine-tuned checkpoint loader (`transformer-local`) and defaults to Hugging Face **`SamLowe/roberta-base-go_emotions`** (`transformer-hub`), retaining a deterministic lexicon engine (`rules`) strictly as a transparent, user-visible fallback.
   - Decision thresholds currently default to uniform `0.5` (`ml/artifacts/emotion_thresholds.json`), with leakage-free 3-way validation-split tuning implemented in `ml/scripts/tune_thresholds.py` and held-out test evaluation in `ml/scripts/evaluate_model.py`.

---

## 3. Discovery & Correction of Target Leakage in Audio Mood Modelling

Early notebook audio-classification experiments initially reported **99–100% accuracy**. Technical auditing revealed **direct target leakage**: discrete four-class mood labels (`happy`, `sad`, `calm`, `energetic`) were constructed using thresholds on `valence` and `energy`, and those same `valence` and `energy` columns were passed as predictor inputs to the classifiers.

Correcting the experiment to eliminate leakage yielded realistic performance:
- Non-leaky Random Forest: **~68% accuracy / ~0.68 weighted F1**
- Non-leaky GMM-labelled Random Forest: **~69% accuracy / ~0.68 weighted F1**
- Unsupervised GMM clustering silhouette score: **≈ 0.0596** (indicating overlapping continuous emotion distributions rather than clean discrete clusters).

**Architectural Consequence:** Instead of forcing songs and emotions into rigid four-class mood buckets, the production system operates directly in **continuous 2D Valence–Arousal space** (`[0, 1] × [0, 1]`), mapping 28 GoEmotions probabilities to a continuous source coordinate and applying smooth transition offsets toward a target mood coordinate.

---

## 4. Hybrid Recommendation & Personalization Architecture

1. **Multilingual Catalogue (55,132 Tracks):** Built reproducibly from public Kaggle Spotify audio-feature datasets overlaid with curated regional metadata covering English, Tamil, Telugu, and Hindi, with explicit `feature_source` provenance (`kaggle_audio_features` vs `curated_proxy`) and internal track IDs decoupled from Spotify track IDs.
2. **Language Precedence:** Explicit prompt language (`"I feel sad and want Tamil songs"`) > Session selector > Saved user language interests (≥50% soft quota) > Unrestricted catalogue. Personalization can never override explicit language constraints.
3. **Indexed Candidate Retrieval:** Composite SQL indexes `(language, valence, energy)` and `(valence, energy)` retrieve a bounded nearest-neighbor pool (~200–970 tracks) in ~4–63 ms rather than scanning all 55k tracks per request.
4. **Vectorized Hybrid Scoring (`hybrid-mood-ranker-v7-vectorized`):** Centralized weights in `ranking_config.py` score target mood (`38%`), learned + saved taste (`18%`), listening context (`14%`), language (`8%`), Familiar ↔ Discover (`7%`), source mood continuity (`6%`), repeat freshness (`6%`), and popularity (`3%`) in ~11 ms via NumPy.
5. **Incremental MMR Diversity Reranking:** Greedy Maximal Marginal Relevance enforces artist diversity (`max_artist_occurrences = 2`; `12/12` unique artists in benchmark scenarios) and balances relevance vs audio/genre variety.
6. **Persistent First-Party Personalization:** `user_taste_profiles` stores recency-weighted (45-day half-life) positive/negative 6D audio centroids, context-specific centroids (separating e.g. gym vs studying taste), and `tanh`-bounded artist/genre/language/context affinities, paired with 14-day exposure decay for repeat suppression.
7. **Signal-Grounded Explanations:** Every track's *"Why this song?"* explanation is generated strictly from its actual ranking breakdown and feature provenance.

---

## 5. Scientifically Valid Evaluation Strategy

- **Tier 1 (Engineering Constraints, Diversity & Latency):** Verified on the full 55,132-track catalogue: `1.0000` language precision across Tamil, Hindi, Telugu, and English; `100%` unique artists (12/12); verified context energy separation (Gym `0.8813` vs Studying `0.2405`); retrieval p50 `27.65 ms`, ranking p50 `11.04 ms`.
- **Tier 2 (Chronological Held-Out User Relevance):** Implements exact `Precision@K`, `Recall@K`, `NDCG@K`, `MAP@K`, `HitRate@K`, and `MRR@K` on strict chronological 70/30 user splits. Explicitly reports `insufficient_data` until ≥30 real first-party interactions exist—never fabricating offline accuracy.

---

## 6. System Architecture, Security & Spotify Integration

- **Stack:** Next.js 16 + React 19 + TypeScript + Tailwind CSS; FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL/SQLite; PyTorch + Hugging Face Transformers; Docker Compose + GitHub Actions CI + Render/Vercel deployment blueprints.
- **Spotify OAuth:** Authorization Code flow with signed JWT state tokens, Fernet-encrypted token persistence, conservative track resolution, and private playlist export that records idempotent `save` signals.
- **Privacy & Security:** Argon2 password hashing, JWT authentication, strict ownership checks, rate limiting, structured JSON logging that redacts raw mood text and credentials, plus user-facing JSON data export, history deletion, and account deletion.

---

## 7. Limitations & Future Work

- **Cold-Start Real Relevance Data:** True offline `NDCG@K` / `Precision@K` and online A/B evaluation require real multi-user longitudinal interaction logs beyond the current development dataset.
- **Regional Metadata Provenance:** A subset of regional tracks without exact Kaggle audio matches retains transparent `curated_proxy` metadata until broader licensed audio-feature datasets are ingested.
- **Uniform Decision Thresholds:** `emotion_thresholds.json` remains at uniform `0.5` until validation-split tuning (`ml/scripts/tune_thresholds.py`) is executed in an environment with GoEmotions dataset download access.
- **Multilingual Mood Input:** `SamLowe/roberta-base-go_emotions` is English-trained; non-English mood descriptions (beyond language keywords) would benefit from a multilingual emotion transformer (e.g., XLM-RoBERTa fine-tuned on multilingual emotion corpora).
- **Approximate Nearest Neighbors / Vector Search:** At >500k tracks, migrating Stage 1 retrieval to PostgreSQL `pgvector` or FAISS IVF-PQ would further scale multi-dimensional audio + embedding retrieval.
