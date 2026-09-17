"use client";

import {
  ChevronDown,
  ExternalLink,
  Heart,
  Play,
  SkipForward,
  ThumbsDown,
} from "lucide-react";
import { useState } from "react";

import { api } from "@/lib/api";
import type { TrackRecommendation } from "@/lib/types";

export function TrackCard({
  track,
  index,
  spotifyUrl,
}: {
  track: TrackRecommendation;
  index: number;
  spotifyUrl?: string | null;
}) {
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState<Set<string>>(new Set());
  const [feedbackError, setFeedbackError] = useState<string | null>(null);
  const resolvedUrl = spotifyUrl ?? track.spotify_url ?? null;

  async function feedback(action: string) {
    if (!track.item_id) return;
    setFeedbackError(null);
    try {
      await api.feedback(track.item_id, action);
      setSent((current) => {
        const next = new Set(current);
        if (action === "like") next.delete("dislike");
        if (action === "dislike") next.delete("like");
        next.add(action);
        return next;
      });
    } catch (error) {
      setFeedbackError(error instanceof Error ? error.message : "Could not save feedback");
    }
  }

  return (
    <article className="card overflow-hidden p-4 md:p-5">
      <div className="flex items-center gap-3 md:gap-4">
        <div className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-[#f0eee6] text-sm font-bold">
          {String(index + 1).padStart(2, "0")}
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="truncate font-semibold tracking-[-0.02em]">{track.track_name}</h3>
          <p className="truncate text-sm text-[#74746d]">{track.artist_name}</p>
          <div className="mt-1 flex flex-wrap gap-1.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-[#6f6d67]">
            <span className="rounded-full bg-[#f2f0ea] px-2 py-1">{track.language}</span>
            <span className="rounded-full bg-[#f2f0ea] px-2 py-1">{track.genre}</span>
            {track.personalized && (
              <span className="rounded-full bg-[#edf7ef] px-2 py-1 text-[#3f714e]">
                taste-learned
              </span>
            )}
            <span className="rounded-full bg-[#eef3f9] px-2 py-1 text-[#50677f]">
              {track.feature_source === "kaggle_audio_features" ? "dataset features" : "curated seed"}
            </span>
          </div>
        </div>

        <div className="hidden rounded-full bg-[#dff4e8] px-3 py-1 text-xs font-semibold md:block">
          {Math.round(track.final_score * 100)}% match
        </div>

        <button
          onClick={() => feedback("like")}
          className={`rounded-full p-2 ${sent.has("like") ? "bg-[#eeebff] text-[#6456d8]" : "hover:bg-[#f0eee8]"}`}
          aria-label="Like"
          title="Like — teach the recommender to prefer similar music"
        >
          <Heart size={18} fill={sent.has("like") ? "currentColor" : "none"} />
        </button>

        <button
          onClick={() => feedback("dislike")}
          className={`rounded-full p-2 ${sent.has("dislike") ? "bg-[#fff0ec] text-[#9a4937]" : "hover:bg-[#f0eee8]"}`}
          aria-label="Not for me"
          title="Not for me — reduce similar recommendations"
        >
          <ThumbsDown size={18} />
        </button>

        <button
          onClick={() => feedback("skip")}
          className={`rounded-full p-2 ${sent.has("skip") ? "bg-[#f2f0ea] text-[#5f5f58]" : "hover:bg-[#f0eee8]"}`}
          aria-label="Skip"
          title="Skip — a lighter negative signal than Not for me"
        >
          <SkipForward size={18} />
        </button>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <button
          onClick={() => setOpen(!open)}
          className="flex items-center gap-1 text-xs font-semibold text-[#6456d8]"
        >
          Why this song?
          <ChevronDown size={14} className={open ? "rotate-180 transition" : "transition"} />
        </button>

        {resolvedUrl ? (
          <a
            href={resolvedUrl}
            target="_blank"
            rel="noreferrer"
            onClick={() => void feedback("open")}
            className="inline-flex items-center gap-2 rounded-full border border-[#d8d6ce] bg-white px-3 py-2 text-xs font-semibold transition hover:-translate-y-px hover:border-[#b8b5aa]"
          >
            <Play size={14} fill="currentColor" /> Play on Spotify <ExternalLink size={13} />
          </a>
        ) : (
          <span className="text-[11px] text-[#888880]">Connect Spotify for an exact track link</span>
        )}
      </div>

      {feedbackError && <p className="mt-3 text-xs text-[#9f402c]">{feedbackError}</p>}

      {open && (
        <div className="mt-3 grid gap-3 border-t border-[#e4e3dc] pt-4 md:grid-cols-[1.5fr_1fr]">
          <p className="text-sm leading-6 text-[#606059]">{track.explanation}</p>
          <div className="grid grid-cols-2 gap-2 text-xs">
            {(Object.entries(track.score_breakdown) as Array<[string, number]>).map(([key, value]) => (
              <div key={key} className="rounded-xl bg-[#f5f4ef] p-2.5">
                <span className="block capitalize text-[#7a7972]">{key.replaceAll("_", " ")}</span>
                <b>{Math.round(value * 100)}%</b>
              </div>
            ))}
          </div>
        </div>
      )}
    </article>
  );
}
