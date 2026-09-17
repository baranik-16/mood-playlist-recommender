"use client";

import {
  Activity,
  BrainCircuit,
  RefreshCw,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import type {
  AffinityItem,
  PersonalizationEvaluation,
  TasteProfile,
} from "@/lib/types";

const featureLabels: Record<string, string> = {
  valence: "Positive mood",
  energy: "Energy",
  danceability: "Danceability",
  acousticness: "Acoustic",
  instrumentalness: "Instrumental",
  speechiness: "Speechiness",
};

function AffinityGroup({
  title,
  items,
}: {
  title: string;
  items: AffinityItem[];
}) {
  return (
    <div className="rounded-2xl border border-[#e4e2da] bg-[#faf9f5] p-4">
      <p className="text-xs font-semibold uppercase tracking-[.12em] text-[#85857d]">
        {title}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        {items.length === 0 ? (
          <span className="text-sm text-[#77776f]">Not enough feedback yet</span>
        ) : (
          items.map((item) => (
            <span
              key={`${title}-${item.name}`}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold ${
                item.score >= 0
                  ? "bg-[#eaf6ee] text-[#3c704c]"
                  : "bg-[#fff0ec] text-[#9a4937]"
              }`}
              title={`Affinity score ${item.score.toFixed(2)}`}
            >
              {item.name} {item.score >= 0 ? "+" : ""}
              {Math.round(item.score * 100)}
            </span>
          ))
        )}
      </div>
    </div>
  );
}

function FeatureProfile({
  title,
  values,
  negative = false,
}: {
  title: string;
  values: Record<string, number> | null;
  negative?: boolean;
}) {
  return (
    <div className="card p-5">
      <div className="flex items-center gap-2">
        {negative ? <ThumbsDown size={17} /> : <ThumbsUp size={17} />}
        <h2 className="font-semibold">{title}</h2>
      </div>
      {!values ? (
        <p className="mt-4 text-sm text-[#76766f]">No signal yet.</p>
      ) : (
        <div className="mt-5 space-y-4">
          {Object.entries(values).map(([feature, value]) => (
            <div key={feature}>
              <div className="flex justify-between text-xs">
                <span>{featureLabels[feature] ?? feature}</span>
                <b>{Math.round(value * 100)}%</b>
              </div>
              <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-[#eceae3]">
                <div
                  className={`h-full rounded-full ${negative ? "bg-[#d77a64]" : "bg-[#6c5ce7]"}`}
                  style={{ width: `${Math.max(0, Math.min(100, value * 100))}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function TasteProfilePage() {
  const [profile, setProfile] = useState<TasteProfile | null>(null);
  const [evaluation, setEvaluation] = useState<PersonalizationEvaluation | null>(null);
  const [loading, setLoading] = useState(true);
  const [rebuilding, setRebuilding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([api.tasteProfile(), api.personalizationEvaluation()])
      .then(([taste, metrics]) => {
        if (!active) return;
        setProfile(taste);
        setEvaluation(metrics);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Could not load taste profile");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const strengthLabel = useMemo(() => {
    const strength = profile?.strength ?? 0;
    if (strength < 0.2) return "Cold start";
    if (strength < 0.5) return "Learning";
    if (strength < 0.8) return "Established";
    return "Strongly personalized";
  }, [profile?.strength]);

  async function rebuild() {
    setRebuilding(true);
    setError(null);
    try {
      const [taste, metrics] = await Promise.all([
        api.rebuildTasteProfile(),
        api.personalizationEvaluation(),
      ]);
      setProfile(taste);
      setEvaluation(metrics);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not rebuild taste profile");
    } finally {
      setRebuilding(false);
    }
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl">
        <div className="flex flex-col justify-between gap-5 md:flex-row md:items-end">
          <div>
            <p className="kicker">Personalization</p>
            <h1 className="mt-2 text-4xl font-semibold tracking-[-.05em]">
              Your music taste, learned from feedback.
            </h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-[#6d6d65]">
              v0.5 learns only from first-party actions inside this app. Likes, saves and opens
              reinforce similar music; skips, dislikes and replacements teach the ranker what to
              avoid. Recent interactions carry more weight than old ones.
            </p>
          </div>
          <button
            type="button"
            onClick={rebuild}
            disabled={rebuilding}
            className="secondary flex items-center gap-2"
          >
            <RefreshCw size={15} className={rebuilding ? "animate-spin" : ""} />
            {rebuilding ? "Rebuilding…" : "Rebuild profile"}
          </button>
        </div>

        {error && <p className="mt-5 rounded-xl bg-[#fff0ec] p-3 text-sm text-[#9f402c]">{error}</p>}

        {loading || !profile ? (
          <div className="card mt-7 p-8 text-sm text-[#77776f]">Loading personalization profile…</div>
        ) : (
          <>
            <section className="mt-7 grid gap-4 md:grid-cols-4">
              <div className="card p-5">
                <div className="flex items-center gap-2 text-[#6456d8]">
                  <BrainCircuit size={18} />
                  <span className="text-xs font-semibold uppercase tracking-[.12em]">Strength</span>
                </div>
                <p className="mt-3 text-3xl font-semibold">{Math.round(profile.strength * 100)}%</p>
                <p className="mt-1 text-xs text-[#72726b]">{strengthLabel}</p>
              </div>

              <div className="card p-5">
                <div className="flex items-center gap-2 text-[#3f714e]">
                  <ThumbsUp size={18} />
                  <span className="text-xs font-semibold uppercase tracking-[.12em]">Positive</span>
                </div>
                <p className="mt-3 text-3xl font-semibold">{profile.positive_count}</p>
                <p className="mt-1 text-xs text-[#72726b]">like · save · open</p>
              </div>

              <div className="card p-5">
                <div className="flex items-center gap-2 text-[#9a4937]">
                  <ThumbsDown size={18} />
                  <span className="text-xs font-semibold uppercase tracking-[.12em]">Negative</span>
                </div>
                <p className="mt-3 text-3xl font-semibold">{profile.negative_count}</p>
                <p className="mt-1 text-xs text-[#72726b]">skip · dislike · replace</p>
              </div>

              <div className="card p-5">
                <div className="flex items-center gap-2 text-[#315f9b]">
                  <Activity size={18} />
                  <span className="text-xs font-semibold uppercase tracking-[.12em]">Signals</span>
                </div>
                <p className="mt-3 text-3xl font-semibold">{profile.event_count}</p>
                <p className="mt-1 text-xs text-[#72726b]">deduplicated feedback events</p>
              </div>
            </section>

            <section className="mt-5 grid gap-4 lg:grid-cols-2">
              <FeatureProfile title="Music you respond positively to" values={profile.positive_centroid} />
              <FeatureProfile title="Music you tend to avoid" values={profile.negative_centroid} negative />
            </section>

            <section className="card mt-5 p-5 md:p-6">
              <div className="flex items-center gap-2">
                <Sparkles size={18} className="text-[#6456d8]" />
                <h2 className="text-lg font-semibold">Learned affinities</h2>
              </div>
              <p className="mt-1 text-sm text-[#707068]">
                Positive scores increase ranking preference; negative scores reduce it. Scores are
                bounded so feedback cannot overwhelm mood and context relevance.
              </p>
              <div className="mt-5 grid gap-3 md:grid-cols-2">
                <AffinityGroup title="Genres" items={profile.top_genres} />
                <AffinityGroup title="Languages" items={profile.top_languages} />
                <AffinityGroup title="Artists" items={profile.top_artists} />
                <AffinityGroup title="Listening contexts" items={profile.top_contexts} />
              </div>
            </section>

            <section className="card mt-5 p-5 md:p-6">
              <h2 className="text-lg font-semibold">Context-specific learning</h2>
              <p className="mt-1 text-sm text-[#707068]">
                Positive feedback is also learned separately by listening context, so your gym profile
                can differ from your studying profile.
              </p>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {(Object.entries(profile.context_event_counts) as Array<[string, number]>).length === 0 ? (
                  <p className="text-sm text-[#77776f]">No context-specific feedback yet.</p>
                ) : (
                  (Object.entries(profile.context_event_counts) as Array<[string, number]>)
                    .sort((a, b) => b[1] - a[1])
                    .map(([context, count]) => (
                      <div key={context} className="rounded-2xl bg-[#f5f4ef] p-4">
                        <p className="capitalize font-semibold">{context}</p>
                        <p className="mt-1 text-xs text-[#77776f]">{count} feedback signals</p>
                      </div>
                    ))
                )}
              </div>
            </section>

            {evaluation && (
              <section className="card mt-5 p-5 md:p-6">
                <h2 className="text-lg font-semibold">Behavioral evaluation readiness</h2>
                <div className="mt-4 grid gap-3 md:grid-cols-4">
                  <div className="rounded-2xl bg-[#f5f4ef] p-4">
                    <p className="text-xs text-[#77776f]">Feedback events</p>
                    <b className="mt-1 block text-xl">{evaluation.feedback_events}</b>
                  </div>
                  <div className="rounded-2xl bg-[#f5f4ef] p-4">
                    <p className="text-xs text-[#77776f]">Unique tracks</p>
                    <b className="mt-1 block text-xl">{evaluation.unique_feedback_tracks}</b>
                  </div>
                  <div className="rounded-2xl bg-[#f5f4ef] p-4">
                    <p className="text-xs text-[#77776f]">Observed positive rate</p>
                    <b className="mt-1 block text-xl">
                      {evaluation.observed_positive_rate == null
                        ? "—"
                        : `${Math.round(evaluation.observed_positive_rate * 100)}%`}
                    </b>
                  </div>
                  <div className="rounded-2xl bg-[#f5f4ef] p-4">
                    <p className="text-xs text-[#77776f]">Evaluation state</p>
                    <b className="mt-1 block text-sm">
                      {evaluation.sufficient_for_behavioral_evaluation
                        ? "Behavioral sample ready"
                        : `${evaluation.minimum_feedback_events - evaluation.feedback_events} more signals target`}
                    </b>
                  </div>
                </div>
                <p className="mt-4 rounded-xl bg-[#f4f3ee] p-3 text-xs leading-5 text-[#66665f]">
                  {evaluation.note}
                </p>
              </section>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
