# Architecture — v0.5

```text
Next.js 16 / React 19
        │
        ▼
FastAPI
  ├── JWT auth / explicit preferences
  ├── GoEmotions transformer runtime
  ├── Mood transition service
  ├── Catalogue retrieval service
  ├── Persistent taste-profile service
  │     ├── recency-weighted feedback
  │     ├── positive/negative centroids
  │     ├── artist/genre/language affinity
  │     └── context-specific centroids
  ├── Recent-exposure / repeat suppression
  ├── Hybrid recommendation ranker
  ├── MMR diversity reranker
  └── Spotify OAuth / resolution / export
        │
        ▼
SQLAlchemy persistence
  ├── users
  ├── mood_sessions
  ├── recommendation_logs/items
  ├── feedback
  ├── user_taste_profiles
  ├── spotify_connections/resolutions
  └── track_catalog
```

## Recommendation request path

1. Transformer predicts multi-label emotion probabilities and current valence/arousal.
2. Transition intent + context produce the target mood.
3. Language intent resolves prompt > session > saved preference.
4. Catalogue retrieval returns a bounded candidate pool.
5. Persistent taste profile provides global and context-specific preference signals.
6. Recent recommendation exposure provides track/artist repeat pressure.
7. v0.5 hybrid ranker scores mood, context, taste, language, discovery, freshness and quality.
8. MMR selection balances relevance and diversity.
9. Ranked items are persisted, explained and optionally resolved/exported through Spotify.

## Personalization safeguards

- A single action cannot dominate ranking; profile strength rises gradually.
- Repeated identical action clicks are deduplicated during profile construction.
- Affinities are bounded with a saturating transform.
- Recent interactions decay less than older interactions.
- Context-specific learning only influences contexts where the user has relevant history.
- Repeat suppression scales with the Familiar ↔ Discover control.
- The product does not claim held-out ranking metrics until the logged data supports them.
