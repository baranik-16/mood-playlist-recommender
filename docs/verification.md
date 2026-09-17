# v0.4 Verification Report

## Automated backend verification

Executed against a clean local SQLite database with the deterministic rules emotion backend for repeatable API tests:

- Python compilation: pass
- Pytest: **23 passed**
- Catalogue bootstrap: pass
- Seed catalogue count: **134**
- Seed language coverage: English 32, Tamil 34, Telugu 34, Hindi 34
- Explicit Tamil request: 12/12 returned tracks Tamil
- Feedback persistence: pass
- Subsequent request reports feedback personalization event count: pass
- Spotify canonical-ID detection and stable internal-ID resolution: pass
- Spotify conservative fuzzy matching/security tests: pass

## Recommendation sanity evaluation

The deterministic scenario harness (`backend/scripts/evaluate_recommender.py`) was run on the bundled seed catalogue.

Across Tamil calm, Hindi sad, Telugu energetic and English upbeat scenarios:

- hard-language constraint precision: **1.00** for every scenario
- maximum tracks from one artist: **2**
- unique-artist ratio: **0.83–1.00**
- mean target-mood similarity: **0.77–0.91**

These are constraint/diversity sanity metrics. They are **not** user-relevance Precision@K, Recall@K or NDCG@K and should not be represented that way.

## Catalogue builder verification

The catalogue builder was exercised with two local fixtures:

1. The original notebook-style schema (`artists`, `track_genre`, full audio feature set).
2. The multilingual schema (`artist_name`, `language`, no required instrumentalness field).

Both produced a valid merged catalogue, correctly matched curated overlay metadata, retained unmatched regional proxy tracks and filtered unsupported languages.

Live public Kaggle download is intentionally left to `scripts/setup-catalog.ps1` on the developer machine because the isolated artifact build environment does not carry user network/cache state.

## Frontend verification

All TypeScript/TSX source files were passed through the TypeScript parser/transpiler with no syntax diagnostics.

A full `npm run build` should still be run locally through `scripts/verify.ps1` after `npm install`, because the artifact build environment does not retain the project's npm dependency tree.

## Transformer verification boundary

The v0.3 transformer runtime is unchanged in v0.4. On the user's machine it was previously confirmed to load successfully (`transformer-hub`/`transformer-local` rather than the rules fallback). The v0.4 tests use a deterministic backend where appropriate so recommendation tests do not depend on downloading large model weights.
