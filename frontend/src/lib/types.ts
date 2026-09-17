export type User = {
  id: string;
  email: string;
  display_name: string;
  preferred_genres: string[];
  preferred_languages: string[];
  exploration_default: number;
};

export type MoodPoint = { valence: number; arousal: number };
export type Emotion = { label: string; probability: number };

export type TrackRecommendation = {
  item_id?: string;
  track_id: string;
  track_name: string;
  artist_name: string;
  spotify_url?: string | null;
  final_score: number;
  score_breakdown: {
    target_mood: number;
    source_continuity: number;
    context_match: number;
    taste_match: number;
    language_match: number;
    discovery: number;
    diversity: number;
  };
  explanation: string;
  valence: number;
  energy: number;
  danceability: number;
  familiarity: number;
  language: string;
  genre: string;
  feature_source: string;
  popularity: number;
  personalized: boolean;
  feedback_events_used: number;
};

export type RecommendationResponse = {
  session_id?: string;
  recommendation_id?: string;
  emotions: Emotion[];
  source_mood: MoodPoint;
  target_mood: MoodPoint;
  context: string;
  transition_intent: string;
  exploration: number;
  requested_languages: string[];
  language_mode: string;
  model_version?: string;
  model_backend?: string;
  algorithm_version: string;
  catalog_size: number;
  candidate_pool_size: number;
  personalization_events: number;
  tracks: TrackRecommendation[];
};

export type JourneyPoint = {
  session_id: string;
  created_at: string;
  valence: number;
  arousal: number;
  dominant_emotion: string;
  context: string;
  transition_intent: string;
};

export type SpotifyStatus = {
  configured: boolean;
  connected: boolean;
  display_name?: string | null;
  account_id?: string | null;
};

export type SpotifyResolvedTrack = {
  recommendation_item_id: string;
  spotify_track_id: string;
  spotify_uri: string;
  spotify_url: string;
};

export type SpotifyResolutionResponse = {
  recommendation_id: string;
  tracks: SpotifyResolvedTrack[];
  unresolved_item_ids: string[];
};

export type SpotifyPlaylistExportResponse = {
  playlist_id: string;
  playlist_name: string;
  playlist_url: string;
  exported_count: number;
  tracks: SpotifyResolvedTrack[];
  unresolved_item_ids: string[];
};

export type HistoryTrack = {
  track_name: string;
  artist_name: string;
  rank: number;
  final_score: number;
};

export type HistoryRecommendation = {
  id: string;
  created_at: string;
  exploration: number;
  tracks: HistoryTrack[];
};

export type HistorySession = {
  id: string;
  created_at: string;
  text_input: string;
  context: string;
  transition_intent: string;
  source_valence: number;
  source_arousal: number;
  target_valence: number;
  target_arousal: number;
  emotions: Emotion[];
  recommendations: HistoryRecommendation[];
};

export type HistoryResponse = { sessions: HistorySession[] };

export type EmotionModelStatus = {
  configured_backend: string;
  active_backend: string;
  active_version: string;
  loaded: boolean;
  using_fallback: boolean;
  model_name?: string | null;
  local_artifact_available: boolean;
  thresholds_configured: boolean;
  last_error?: string | null;
};


export type CatalogStatus = {
  total_tracks: number;
  languages: Record<string, number>;
  feature_sources: Record<string, number>;
  using_full_catalog: boolean;
};
