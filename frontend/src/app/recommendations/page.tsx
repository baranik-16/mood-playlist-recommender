"use client";

import { AlertTriangle, CheckCircle2, ExternalLink, Music2, RefreshCw, Save, Unplug } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";

import { AppShell } from "@/components/AppShell";
import { MoodTransitionPanel } from "@/components/MoodTransitionPanel";
import { TrackCard } from "@/components/TrackCard";
import { api } from "@/lib/api";
import type {
  RecommendationResponse,
  SpotifyPlaylistExportResponse,
  SpotifyStatus,
} from "@/lib/types";

function subscribeToSessionStorage() {
  return () => {};
}

function getRecommendationSnapshot() {
  return window.sessionStorage.getItem("last_recommendation");
}

function getServerRecommendationSnapshot() {
  return null;
}

export default function RecommendationsPage() {
  const rawRecommendation = useSyncExternalStore(
    subscribeToSessionStorage,
    getRecommendationSnapshot,
    getServerRecommendationSnapshot,
  );

  const result = useMemo<RecommendationResponse | null>(() => {
    if (!rawRecommendation) return null;

    try {
      return JSON.parse(rawRecommendation) as RecommendationResponse;
    } catch {
      return null;
    }
  }, [rawRecommendation]);

  const [spotifyStatus, setSpotifyStatus] = useState<SpotifyStatus | null>(null);
  const [spotifyLinks, setSpotifyLinks] = useState<Record<string, string>>({});
  const [spotifyLoading, setSpotifyLoading] = useState(false);
  const [spotifyError, setSpotifyError] = useState<string | null>(null);
  const [exportResult, setExportResult] = useState<SpotifyPlaylistExportResponse | null>(null);

  useEffect(() => {
    let active = true;

    api
      .spotifyStatus()
      .then((status) => {
        if (active) setSpotifyStatus(status);
      })
      .catch(() => {
        if (active) setSpotifyStatus(null);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!result?.recommendation_id || !spotifyStatus?.connected) return;

    let active = true;

    api
      .spotifyResolveRecommendation(result.recommendation_id)
      .then((response) => {
        if (!active) return;

        setSpotifyError(null);
        setSpotifyLinks(
          Object.fromEntries(
            response.tracks.map((track) => [
              track.recommendation_item_id,
              track.spotify_url,
            ]),
          ),
        );
      })
      .catch((error) => {
        if (active) {
          setSpotifyError(
            error instanceof Error
              ? error.message
              : "Could not resolve Spotify links",
          );
        }
      });

    return () => {
      active = false;
    };
  }, [result?.recommendation_id, spotifyStatus?.connected]);

  const playlistName = useMemo(() => {
    const dominant = result?.emotions[0]?.label;
    return dominant ? `Mood Playlist · ${dominant}` : "Mood Playlist";
  }, [result?.emotions]);

  async function exportToSpotify() {
    if (!result?.recommendation_id) return;

    setSpotifyLoading(true);
    setSpotifyError(null);

    try {
      const exported = await api.spotifyExportPlaylist({
        recommendation_id: result.recommendation_id,
        name: playlistName,
        public: false,
      });

      setExportResult(exported);
      setSpotifyLinks((current) => ({
        ...current,
        ...Object.fromEntries(
          exported.tracks.map((track) => [
            track.recommendation_item_id,
            track.spotify_url,
          ]),
        ),
      }));
    } catch (error) {
      setSpotifyError(
        error instanceof Error
          ? error.message
          : "Could not export playlist to Spotify",
      );
    } finally {
      setSpotifyLoading(false);
    }
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl">
        {!result ? (
          <div className="card p-10 text-center">
            <h1 className="text-3xl font-semibold tracking-[-.04em]">
              No playlist yet.
            </h1>
            <p className="mt-2 text-[#707068]">
              Start with a mood session and your recommendations will appear here.
            </p>
            <Link href="/mood" className="primary mt-6 inline-block">
              Create playlist
            </Link>
          </div>
        ) : (
          <>
            <div className="flex flex-col justify-between gap-5 md:flex-row md:items-end">
              <div>
                <p className="kicker">Your playlist</p>
                <h1 className="mt-2 text-4xl font-semibold tracking-[-.05em]">
                  A route from {result.emotions[0]?.label ?? "your mood"}.
                </h1>
                <p className="mt-2 text-[#6d6d65] capitalize">
                  {result.context} · {result.transition_intent} · {Math.round(result.exploration * 100)}% discovery
                </p>

                <div className="mt-3 flex flex-wrap gap-2 text-xs">
                  <span
                    className={`rounded-full px-3 py-1.5 font-semibold ${
                      (result.model_backend ?? "legacy") === "rules"
                        ? "bg-[#fff3df] text-[#79592a]"
                        : "bg-[#efedff] text-[#6456d8]"
                    }`}
                  >
                    Emotion model · {result.model_backend ?? "legacy"}
                  </span>

                  <span
                    className="max-w-full truncate rounded-full bg-[#f3f2ed] px-3 py-1.5 text-[#6e6e67]"
                    title={result.model_version ?? "Previous recommendation format"}
                  >
                    {result.model_version ?? "Previous recommendation"}
                  </span>

                  <span className="rounded-full bg-[#eaf3ff] px-3 py-1.5 font-semibold text-[#315f9b]">
                    {(result.catalog_size ?? 0).toLocaleString()} catalog tracks · {result.candidate_pool_size ?? 0} candidates
                  </span>

                  <span className="rounded-full bg-[#edf7ef] px-3 py-1.5 font-semibold text-[#3f714e]">
                    {(result.personalization_events ?? 0) > 0
                      ? `${result.personalization_events} feedback signals · ${Math.round((result.personalization_strength ?? 0) * 100)}% personalization strength`
                      : "Taste learning ready"}
                  </span>
                </div>

                {result.requested_languages.length > 0 && (
                  <p className="mt-2 text-sm text-[#6456d8]">
                    {result.language_mode === "prompt"
                      ? `Language request detected in your description: ${result.requested_languages.join(", ")}. This playlist is language-restricted.`
                      : result.language_mode === "session"
                        ? `Session language: ${result.requested_languages.join(", ")}.`
                        : `Using saved language interests: ${result.requested_languages.join(", ")}.`}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap gap-2">
                {spotifyStatus?.connected ? (
                  <button
                    onClick={exportToSpotify}
                    disabled={spotifyLoading || !result.recommendation_id}
                    className="primary flex items-center gap-2"
                  >
                    <Save size={15} />
                    {spotifyLoading
                      ? "Working with Spotify…"
                      : "Save playlist to Spotify"}
                  </button>
                ) : (
                  <Link href="/settings" className="primary flex items-center gap-2">
                    <Music2 size={15} /> Connect Spotify
                  </Link>
                )}

                <Link href="/mood" className="secondary flex w-fit items-center gap-2">
                  <RefreshCw size={15} /> New session
                </Link>
              </div>
            </div>

            {exportResult && (
              <div className="mt-6 flex flex-col justify-between gap-3 rounded-[20px] border border-[#cce7d5] bg-[#eef9f2] p-4 md:flex-row md:items-center">
                <div className="flex items-start gap-3">
                  <CheckCircle2 className="mt-0.5 text-[#38734c]" size={20} />
                  <div>
                    <p className="text-sm font-semibold">
                      Playlist created in Spotify
                    </p>
                    <p className="mt-1 text-xs text-[#57705f]">
                      {exportResult.exported_count} tracks exported
                      {exportResult.unresolved_item_ids.length
                        ? ` · ${exportResult.unresolved_item_ids.length} could not be matched`
                        : ""}
                      .
                    </p>
                  </div>
                </div>

                <a
                  href={exportResult.playlist_url}
                  target="_blank"
                  rel="noreferrer"
                  className="secondary inline-flex items-center gap-2 text-sm"
                >
                  Open playlist in Spotify <ExternalLink size={14} />
                </a>
              </div>
            )}

            {spotifyStatus?.connected && (
              <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-[#6d6d65]">
                <span className="rounded-full bg-[#e7f6ec] px-3 py-1.5 font-semibold text-[#3f714e]">
                  Spotify connected
                  {spotifyStatus.display_name
                    ? ` as ${spotifyStatus.display_name}`
                    : ""}
                </span>

                {Object.keys(spotifyLinks).length > 0 && (
                  <span>
                    Exact Spotify links resolved for {Object.keys(spotifyLinks).length} tracks
                  </span>
                )}
              </div>
            )}

            {result.model_backend === "rules" && (
              <div className="mt-4 flex items-start gap-2 rounded-xl bg-[#fff3df] p-3 text-xs leading-5 text-[#79592a]">
                <AlertTriangle size={15} className="mt-0.5 shrink-0" />
                <span>
                  Deterministic rules fallback was used for this session because the GoEmotions
                  transformer was unavailable. Check Settings → Emotion model to verify transformer
                  runtime status.
                </span>
              </div>
            )}

            {spotifyStatus && !spotifyStatus.configured && (
              <div className="mt-4 flex items-center gap-2 rounded-xl bg-[#fff3df] p-3 text-xs text-[#79592a]">
                <Unplug size={14} /> Spotify app credentials have not been configured in the backend yet.
              </div>
            )}

            {spotifyError && (
              <p className="mt-4 rounded-xl bg-[#fff0ec] p-3 text-sm text-[#9f402c]">
                {spotifyError}
              </p>
            )}

            <div className="mt-7">
              <MoodTransitionPanel
                source={result.source_mood}
                target={result.target_mood}
                context={result.context}
                intent={result.transition_intent}
              />
            </div>

            <section className="mt-5 card p-5 md:p-6">
              <p className="kicker">Mood blend</p>
              <div className="mt-4 grid gap-x-8 gap-y-4 md:grid-cols-2">
                {result.emotions.map((emotion) => (
                  <div key={emotion.label}>
                    <div className="flex justify-between text-sm">
                      <span className="capitalize">{emotion.label}</span>
                      <b>{Math.round(emotion.probability * 100)}%</b>
                    </div>
                    <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-[#eceae3]">
                      <div
                        className="h-full rounded-full bg-[#6c5ce7]"
                        style={{ width: `${emotion.probability * 100}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </section>

            <section className="mt-8">
              <div className="mb-4 flex flex-col justify-between gap-2 md:flex-row md:items-end">
                <div>
                  <p className="kicker">Ranked for you</p>
                  <h2 className="mt-2 text-2xl font-semibold tracking-[-.04em]">
                    Why each track made the cut
                  </h2>
                </div>

                {spotifyStatus?.connected && Object.keys(spotifyLinks).length > 0 && (
                  <span className="text-xs text-[#6e6e67]">
                    Exact Spotify links resolved for {Object.keys(spotifyLinks).length} tracks
                  </span>
                )}
              </div>

              <div className="space-y-3">
                {result.tracks.length === 0 ? (
                  <div className="card p-8 text-center">
                    <p className="font-semibold">No matching tracks found for this filter.</p>
                    <p className="mt-2 text-sm text-[#6d6d65]">
                      Try broadening your language filter or adjusting your mood transition in a new session.
                    </p>
                  </div>
                ) : (
                  result.tracks.map((track, index) => (
                    <TrackCard
                      key={`${track.track_id}-${index}`}
                      track={track}
                      index={index}
                      spotifyUrl={track.item_id ? spotifyLinks[track.item_id] : null}
                    />
                  ))
                )}
              </div>
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}
