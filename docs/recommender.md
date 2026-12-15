# Hybrid Recommender & Personalization

## 1. Two-Stage Retrieval + Vectorized Ranking Pipeline

The catalogue holds **55,132 normalized tracks** (built reproducibly via `scripts/setup-catalog.ps1` from public Kaggle Spotify audio features overlaid with curated regional metadata, plus a ~134-track bundled seed for offline/CI bootstrap).

### Stage 1 — SQL Bounding-Box Retrieval (`app/services/catalog.py`)

Instead of scanning all 55,132 rows in Python on every request, SQL queries use composite indexes (`ix_track_catalog_lang_val_eng` and `ix_track_catalog_val_eng`) to fetch the nearest ~200–970 tracks around `(target.valence, target.arousal)` within an adaptive bounding box (`radius = 0.20 → 0.38 → 0.70`), guaranteeing soft preferred-language representation when no hard language filter is active.

### Stage 2 — NumPy-Vectorized Hybrid Scoring (`app/services/recommendation_engine.py`)

All weights live in `app/services/ranking_config.py` (`BaseRankingWeights`, validated to sum to `1.00`):

| Signal | Weight | Computation |
| --- | --- | --- |
| **Target Mood Match** | **38%** | $1 - \frac{\sqrt{(v - v_{\text{target}})^2 + (e - a_{\text{target}})^2}}{\sqrt{2}}$ |
| **Learned + Saved Taste** | **18%** | Blended $(1 - s)\cdot\text{explicit} + s\cdot\text{learned}$ across 6D positive/negative centroids, context-specific centroids, and bounded artist/genre/language/context affinities |
| **Context Compatibility** | **14%** | `1.0` for matching context tag; otherwise configurable audio-feature rule (e.g., studying favors low energy, high instrumentalness, low speechiness; gym favors high energy and danceability) |
| **Language Alignment** | **8%** | Hard filter for explicit prompt/session requests; soft quota (≥50% of playlist) + score boost for saved language preferences |
| **Familiar ↔ Discover** | **7%** | $(1 - \epsilon)\cdot\text{familiarity} + \epsilon\cdot(1 - \text{familiarity})$ |
| **Source Mood Continuity** | **6%** | Keeps transitions musically smooth relative to starting mood |
| **Repeat Freshness** | **6%** | $1 - \text{repeat\_pressure} \cdot (0.40 + 0.60\epsilon)$ using 14-day exponential decay on recent track (78%) & artist (22%) exposures |
| **Popularity / Quality** | **3%** | Normalized track popularity |

### Stage 3 — Incremental MMR Diversity Reranking

After base scoring, greedy Maximal Marginal Relevance selects tracks using an incremental `max_sim` NumPy vector ($O(K \cdot N)$ instead of $O(K^2 \cdot N)$):

$$
\text{MMR}(i) = \lambda(\epsilon) \cdot \text{base\_score}(i) + (1 - \lambda(\epsilon)) \cdot (1 - \max_{j \in S} \text{sim}(i, j))
$$

where $\lambda(\epsilon) = 0.88 - 0.18\epsilon$, same-artist similarity has a `0.98` floor, same-genre has a `0.76` floor, and `max_artist_occurrences = 2` whenever eligible alternatives exist.

## 2. Language Precedence

1. **Explicit language in mood text** (e.g., `"I feel sad and want Tamil songs"`, `"energetic Hindi songs for the gym"`, Unicode Tamil/Telugu/Hindi aliases) → **Hard constraint** (personalization cannot override).
2. **Session language selector** → **Hard constraint**.
3. **Saved preferred languages** → **Soft personalization + ≥50% slot quota**.
4. **None** → Full catalogue eligible.

## 3. Persistent First-Party Personalization (`app/services/preference_profile.py`)

- **Action Weights:** `save (+1.30)`, `like (+1.00)`, `open (+0.18)`, `skip (-0.82)`, `replace (-0.92)`, `dislike (-1.10)`.
- **Recency Decay:** Exponential half-life of **45 days** ($0.5^{\Delta t / 45}$).
- **Exposure Decay:** Exponential half-life of **14 days** over a 60-day lookback window.
- **Gradual Confidence Ramp:** $\text{strength} = 1 - e^{-\text{mass}/7.5}$, so cold-start users have `strength = 0.0` and a single click never overwhelms mood relevance.
- **Bounded Affinities:** `tanh(raw / scale)` bounds artist, genre, language, and context affinities strictly inside $(-1, 1)$.
- **Context-Specific Learning:** Separate positive audio centroids per listening context (scaled by $\min(1, n_{\text{context}}/8)$) allow distinct gym vs studying tastes.
- **Idempotency & Mutual Exclusion:** Enforced in both API routes (`like` replaces `dislike` and vice versa; duplicate actions update in place) and the DB unique constraint `uq_feedback_user_item_action`.

## 4. Signal-Grounded Explanations ("Why This Song?")

Every track's `explanation` string is synthesized directly from its actual `score_breakdown` values (`target_mood`, `context_match`, `language_match`, `taste_match`, `repeat_freshness`, `discovery`, `diversity`) plus its transparent `feature_source` (`dataset-derived audio features` vs `curated development mood features`).
