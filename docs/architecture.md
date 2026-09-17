# Architecture — v0.4

```text
Next.js 16 / React 19
        │
        │ HTTPS / REST
        ▼
FastAPI
  ├── JWT auth / user preferences
  ├── GoEmotions transformer runtime
  ├── Mood transition service
  ├── Catalogue retrieval service
  ├── Feedback taste-profile service
  ├── Hybrid recommendation ranker
  ├── Diversity reranker
  └── Spotify OAuth / resolution / export
        │
        ▼
SQLAlchemy persistence
  ├── users
  ├── mood_sessions
  ├── recommendation_logs/items
  ├── feedback
  ├── spotify_connections/resolutions
  └── track_catalog
```

## Recommendation request path

1. `MoodEngine` predicts a multi-label emotion vector and computes source valence/arousal.
2. Transition intent + listening context produce the target mood point.
3. Language intent is resolved with prompt > session > saved-preference priority.
4. `CatalogService.retrieve` fetches a bounded candidate pool close to the target mood, enforcing strict language filters when required.
5. `PreferenceProfileService` converts prior feedback into positive/negative audio-feature centroids plus genre/language affinities.
6. `RecommendationEngine` computes hybrid relevance scores.
7. An MMR-style selector balances relevance against artist/feature redundancy.
8. Selected items are persisted and can then be resolved/exported through Spotify.

## Catalogue modes

### Bundled seed
Always available. 134 curated tracks across English/Tamil/Telugu/Hindi. Feature provenance is `curated_proxy`.

### Full dataset
Built with `scripts/setup-catalog.ps1`. The default source is a public multilingual Kaggle catalogue with explicit English/Tamil/Telugu/Hindi labels and audio features; the original notebook dataset is available as an alternate source. Valid dataset rows are marked `kaggle_audio_features`; unmatched overlay songs remain explicit proxy rows.

## Scoring

Base score weights:

- target mood: 43%
- source continuity: 8%
- context: 15%
- taste: 15%
- language: 8%
- discovery: 8%
- popularity/quality: 3%

Diversity is applied in the selection stage rather than hidden inside the base match percentage.
