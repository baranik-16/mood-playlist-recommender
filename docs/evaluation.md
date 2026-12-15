# Evaluation Methodology & Verified Benchmarks

## 1. Scientific Evaluation Separation

A core principle of this project is **never confusing engineering constraint checks with real user-relevance metrics**. Our evaluation suite (`backend/app/services/offline_evaluation.py`, CLI `backend/scripts/evaluate_offline_recommender.py`) strictly separates two tiers:

1. **Tier 1 — Deterministic Engineering, Diversity, Coverage & Latency Benchmarks:** Verifies hard language precision, context energy separation, artist diversity, intra-list diversity (ILD), novelty, candidate pool size, and end-to-end latency on the real 55,132-track catalogue.
2. **Tier 2 — Chronological Held-Out Implicit-Feedback Evaluation:** Implements exact IR ranking metrics (`Precision@K`, `Recall@K`, `NDCG@K`, `MAP@K`, `HitRate@K`, `MRR@K`) using a leakage-free temporal train/test split (first 70% timestamps fit the user taste profile; final 30% timestamps serve as held-out evaluation). When total real feedback events are below the minimum threshold (`30` events / `10` per user), the evaluator **explicitly reports `status: "insufficient_data"` and `heldout_metrics: null`** rather than fabricating relevance scores.

## 2. Verified Engineering Results (Full 55,132-Track Catalogue)

Measured via `python backend/scripts/evaluate_offline_recommender.py` on `backend/mood_playlist.db` (`using_full_catalog: true`, `k = 12`):

| Scenario | Context | Strict Language | Pool Size | Lang Precision | Unique Artists | Max/Artist | Target Mood Sim | Mean Energy | ILD | Retrieval (ms) | Ranking (ms) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `calm_tamil` | relaxing | tamil | 900 | **1.0000** | **100%** (12/12) | 1 | 0.9781 | 0.2628 | 0.1365 | 27.65 | 11.79 |
| `sad_hindi` | relaxing | hindi | 900 | **1.0000** | **100%** (12/12) | 1 | 0.9765 | 0.2811 | 0.1427 | 14.68 | 10.29 |
| `energetic_telugu` | gym | telugu | 196 | **1.0000** | **100%** (12/12) | 1 | 0.9704 | 0.8896 | 0.0996 | 4.11 | 2.42 |
| `upbeat_english` | driving | english | 900 | **1.0000** | **100%** (12/12) | 1 | 0.9807 | 0.7385 | 0.1200 | 42.66 | 11.24 |
| `study_focus_any` | studying | — | 900 | 1.0000 | **100%** (12/12) | 1 | 0.9739 | **0.2405** | 0.1451 | 28.73 | 12.05 |
| `gym_boost_any` | gym | — | 900 | 1.0000 | **100%** (12/12) | 1 | 0.9848 | **0.8813** | 0.1302 | 62.86 | 11.04 |

- **Context separation check:** Gym mean energy (`0.8813`) dramatically exceeds Studying mean energy (`0.2405`).
- **Offline user-relevance status on current dev DB:** `insufficient_data` (10 deduplicated dev feedback events < 30 required). All IR metric formulas (`Precision@K`, `Recall@K`, `NDCG@K`, `MAP@K`, `HitRate@K`, `MRR@K`) and the leakage-free chronological pipeline are verified by automated unit tests in `backend/tests/test_offline_evaluation.py`.

## 3. Performance Optimization Before vs. After (55,132 Tracks)

| Operation | Baseline (v0.5 Python loops) | Optimized (Composite Indexes + NumPy + Incremental MMR + Status Cache) | Speedup |
| --- | ---: | ---: | ---: |
| Catalogue status query | 22.7 ms | **0.01 ms** (cached) | ~2,270× |
| Ranking + MMR (900 strict candidates) | 137.2 ms | **11.9 ms** | **11.5×** |
| Ranking + MMR (970 preferred candidates) | 125.3 ms | **11.2 ms** | **11.2×** |
| Full strict request (retrieve + rank + status) | 183.9 ms | **42.0 ms** | **4.4×** |
| Full preferred-language request | 310.0 ms | **127.3 ms** | **2.4×** |
| Backend test suite (`pytest`) | 54.25 s (26 tests) | **10.31 s (44 tests)** | **5.3× faster with 1.7× tests** |
