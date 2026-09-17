# API additions — v0.4

Existing v0.3 auth, mood, history, feedback, model and Spotify routes are preserved.

## GET `/api/v1/catalog/status`

Returns catalogue diagnostics:

```json
{
  "total_tracks": 134,
  "languages": {"english": 32, "tamil": 34, "telugu": 34, "hindi": 34},
  "feature_sources": {"curated_proxy": 134},
  "using_full_catalog": false
}
```

After `setup-catalog.ps1`, `using_full_catalog` becomes true when imported dataset rows are present.

## POST `/api/v1/recommendations/generate`

Response now also includes:

- `algorithm_version`
- `catalog_size`
- `candidate_pool_size`
- `personalization_events`

Each track score breakdown contains:

- `target_mood`
- `source_continuity`
- `context_match`
- `taste_match`
- `language_match`
- `discovery`
- `diversity`

Track metadata also exposes `feature_source`, `popularity`, `personalized` and `feedback_events_used`.
