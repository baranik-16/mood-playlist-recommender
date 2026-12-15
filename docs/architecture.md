# Architecture

## System Overview

The **AI-Powered Mood-Based Music Recommendation Platform** combines transformer-based multi-label emotion detection, continuous valence/arousal mood transitions, SQL-indexed multilingual candidate retrieval, persistent recency-weighted personalization, NumPy-vectorized hybrid ranking + MMR diversity reranking, and OAuth-based Spotify playlist export.

```mermaid
flowchart TD
    User["User (Web Browser)"] --> FE["Next.js 16 / React 19 / TypeScript"]
    FE -->|"HTTPS + Bearer JWT"| API["FastAPI Backend (v1.0.0)"]

    subgraph Core["FastAPI Services"]
        API --> MW["Observability & Rate-Limit Middleware"]
        MW --> Auth["JWT Auth & Privacy Controls"]
        MW --> Emotion["GoEmotions Transformer Runtime<br/>(Local -> HF Hub -> Transparent Rules Fallback)"]
        Emotion --> VA["Continuous Valence/Arousal<br/>+ Transition & Context Engine"]
        VA --> Lang["Language Intent Parser<br/>(Prompt > Session > Saved > All)"]
        Lang --> Ret["SQL Bounding-Box Retrieval<br/>(Composite Indexes on 55k Catalogue)"]
        Ret --> Taste["Persistent Taste Profile<br/>(45d Recency Decay + Context Centroids)"]
        Ret --> Exp["Exposure Tracker<br/>(14d Repeat Decay)"]
        Taste --> Rank["NumPy Vectorized Hybrid Ranker<br/>+ Incremental MMR Diversity"]
        Exp --> Rank
        Rank --> Explain["Signal-Grounded Explainer<br/>('Why this song?')"]
        Explain --> Spotify["Spotify OAuth / Track Resolution / Export"]
    end

    Auth --> DB[("PostgreSQL / SQLite<br/>(Alembic Migrations)")]
    Ret --> DB
    Taste --> DB
    Exp --> DB
    Spotify --> DB
    Spotify -.->|"OAuth 2.0 Authorization Code"| SpotifyAPI["Spotify Web API"]
```

## Request Lifecycle (`/api/v1/recommendations/generate`)

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Next.js Frontend
    participant API as FastAPI
    participant ML as GoEmotions Transformer
    participant DB as PostgreSQL / SQLite
    participant RE as Vectorized Ranker

    U->>FE: Enter free-text mood + transition + context + discovery
    FE->>API: POST /api/v1/recommendations/generate (JWT)
    API->>ML: Predict 28-label GoEmotions probabilities
    ML-->>API: Multi-label emotions -> source (valence, arousal)
    API->>API: Apply transition intent + context -> target (valence, arousal)
    API->>API: Resolve language precedence (Prompt > Session > Saved)
    API->>DB: Bounding-box SQL retrieval (indexed valence/energy/language)
    DB-->>API: Bounded candidate pool (~200-970 tracks)
    API->>DB: Load persisted UserTasteProfile + recent exposure
    API->>RE: Vectorized base scoring + incremental MMR diversity rerank
    RE-->>API: Top-K tracks + real score breakdowns + explanations
    API->>DB: Persist MoodSession, RecommendationLog, RecommendationItems
    API-->>FE: Structured RecommendationResponse + latency telemetry headers
```

## Key Design Decisions

1. **Continuous Valence/Arousal over Rigid Buckets:** Historical clustering (GMM silhouette `0.0596`) showed sharp four-class boundaries distort nuanced emotional states. Mapping 28 GoEmotions probabilities onto continuous `(valence, arousal)` coordinates enables smooth transitions (`match`, `calm`, `uplift`, `energize`, `focus`, `surprise`).
2. **Centralized Configuration (`app/services/ranking_config.py`):** All base ranking weights, context heuristics, MMR parameters, and personalization decay constants live in typed dataclasses validated to sum to `1.0`.
3. **Stable Internal Track IDs:** Recommendation items and feedback reference internal `track_id` values independent of Spotify track IDs, keeping historical feedback joinable across seed-to-full catalogue upgrades.
4. **Transparent Model Fallback:** `ResilientEmotionModel` prioritizes a locally exported checkpoint (`transformer-local`), then Hugging Face `SamLowe/roberta-base-go_emotions` (`transformer-hub`, checking local cache first), and falls back to `rules` only when explicitly permitted—always surfacing `active_backend` and `using_fallback` to the API and UI.
5. **Privacy-by-Design Observability:** Structured JSON logs record request IDs, status codes, and latency metrics (`inference_ms`, `retrieval_ms`, `ranking_ms`, `total_ms`) while redacting raw mood text, passwords, JWTs, and OAuth tokens.
