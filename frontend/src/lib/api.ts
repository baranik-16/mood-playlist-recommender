import type {
  RecommendationResponse,
  SpotifyPlaylistExportResponse,
  SpotifyResolutionResponse,
  SpotifyStatus,
  HistoryResponse,
  User,
  EmotionModelStatus,
  CatalogStatus,
  TasteProfile,
  PersonalizationEvaluation,
} from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1";

function token() {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem("mood_token");
}

function validationMessage(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return null;

  return detail
    .map((error) => {
      if (!error || typeof error !== "object") return "Invalid input";
      const item = error as { msg?: unknown; loc?: unknown[] };
      const message = typeof item.msg === "string" ? item.msg : "Invalid input";
      const field = Array.isArray(item.loc) && item.loc.length > 0 ? item.loc[item.loc.length - 1] : null;
      return field ? `${String(field)}: ${message}` : message;
    })
    .join(" • ");
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const auth = token();
  const headers = new Headers(init?.headers);

  if (init?.body != null) {
    headers.set("Content-Type", "application/json");
  }
  if (auth) {
    headers.set("Authorization", `Bearer ${auth}`);
  }

  const res = await fetch(`${API_URL}${path}`, { ...init, headers });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      message = validationMessage(body.detail) ?? message;
    } catch {
      // Keep the HTTP fallback message when the response is not JSON.
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

export const api = {
  async signup(payload: { email: string; display_name: string; password: string }) {
    return request<{ access_token: string; user: User }>("/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async login(payload: { email: string; password: string }) {
    return request<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  me: () => request<User>("/users/me"),
  updatePreferences: (
    payload: Partial<
      Pick<User, "preferred_genres" | "preferred_languages" | "exploration_default">
    >,
  ) => request<User>("/users/me/preferences", { method: "PATCH", body: JSON.stringify(payload) }),
  exportMyData: () => request<Record<string, unknown>>("/users/me/export"),
  clearMyHistory: () =>
    request<{ deleted_sessions: number; deleted_feedback: number }>("/users/me/history", {
      method: "DELETE",
    }),
  deleteMyAccount: () => request<void>("/users/me", { method: "DELETE" }),
  generateRecommendations: (payload: {
    text: string;
    context: string;
    transition_intent: string;
    exploration: number;
    count: number;
    language?: string | null;
  }) => request<RecommendationResponse>("/recommendations/generate", { method: "POST", body: JSON.stringify(payload) }),
  journey: () =>
    request<{
      points: import("@/lib/types").JourneyPoint[];
      average_valence: number | null;
      average_arousal: number | null;
    }>("/journey"),
  history: () => request<HistoryResponse>("/history"),
  feedback: (recommendation_item_id: string, action: string) =>
    request("/feedback", {
      method: "POST",
      body: JSON.stringify({ recommendation_item_id, action }),
    }),
  emotionModelStatus: () => request<EmotionModelStatus>("/models/emotion/status"),
  catalogStatus: () => request<CatalogStatus>("/catalog/status"),
  tasteProfile: () => request<TasteProfile>("/personalization/profile"),
  rebuildTasteProfile: () =>
    request<TasteProfile>("/personalization/profile/rebuild", { method: "POST" }),
  personalizationEvaluation: () =>
    request<PersonalizationEvaluation>("/personalization/evaluation"),
  spotifyStatus: () => request<SpotifyStatus>("/spotify/status"),
  spotifyConnect: () => request<{ authorize_url: string }>("/spotify/connect"),
  spotifyDisconnect: () => request<void>("/spotify/connection", { method: "DELETE" }),
  spotifyResolveRecommendation: (recommendationId: string) =>
    request<SpotifyResolutionResponse>(
      `/spotify/recommendations/${encodeURIComponent(recommendationId)}/resolve`,
      { method: "POST" },
    ),
  spotifyExportPlaylist: (payload: { recommendation_id: string; name?: string; public?: boolean }) =>
    request<SpotifyPlaylistExportResponse>("/spotify/playlists/export", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export function persistAuth(accessToken: string, user: User) {
  window.localStorage.setItem("mood_token", accessToken);
  window.localStorage.setItem("mood_user", JSON.stringify(user));
}

export function logout() {
  window.localStorage.removeItem("mood_token");
  window.localStorage.removeItem("mood_user");
}
