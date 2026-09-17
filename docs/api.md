# API additions — v0.5

All v0.4 routes remain available.

## GET `/api/v1/personalization/profile`

Returns the persisted first-party taste model, including:

- feedback event counts and personalization strength
- positive/negative audio-feature centroids
- top genre/language/artist/context affinities
- context-specific feature centroids and event counts
- last feedback/update timestamps

## POST `/api/v1/personalization/profile/rebuild`

Rebuilds the user's profile from existing feedback and persists it. Useful after upgrading from v0.4 because historical feedback can be incorporated immediately.

## GET `/api/v1/personalization/evaluation`

Returns observed first-party feedback diagnostics such as positive/save/skip-dislike rates and sample-size readiness. These values are explicitly not labelled Precision@K, Recall@K or NDCG.

## POST `/api/v1/feedback`

The response now also returns:

- `profile_event_count`
- `personalization_strength`

The taste profile is refreshed in the same transaction after valid feedback.

## POST `/api/v1/recommendations/generate`

Response additions:

- `personalization_strength`
- `recent_exposure_items`

Each track adds:

- `personalization_strength`
- score component `repeat_freshness`

The algorithm version is `hybrid-mood-ranker-v6-personalized`.
