"use client";

import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { JourneyChart } from "@/components/JourneyChart";
import { api } from "@/lib/api";
import type { HistorySession, JourneyPoint } from "@/lib/types";

export default function HistoryPage() {
  const [points, setPoints] = useState<JourneyPoint[]>([]);
  const [sessions, setSessions] = useState<HistorySession[]>([]);

  useEffect(() => {
    Promise.all([api.journey(), api.history()])
      .then(([journey, history]) => {
        setPoints(journey.points);
        setSessions(history.sessions);
      })
      .catch(() => {});
  }, []);

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl">
        <p className="kicker">Mood Journey</p>
        <h1 className="mt-2 text-4xl font-semibold tracking-[-.05em]">Your emotional listening history.</h1>
        <p className="mt-2 text-[#6d6d65]">A private timeline of what you entered, what you wanted from music, and the playlists created.</p>

        <section className="card mt-7 p-6"><JourneyChart points={points} /></section>

        <section className="mt-6 space-y-3">
          {sessions.map((session) => (
            <article key={session.id} className="card p-5">
              <div className="flex flex-col justify-between gap-3 md:flex-row">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[.12em] text-[#77776f]">{new Date(session.created_at).toLocaleString()}</p>
                  <h2 className="mt-2 text-lg font-semibold">“{session.text_input}”</h2>
                  <p className="mt-2 text-sm capitalize text-[#6d6d65]">{session.context} · {session.transition_intent}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {session.emotions.slice(0, 3).map((emotion) => (
                    <span key={emotion.label} className="h-fit rounded-full bg-[#eeebff] px-3 py-1 text-xs font-semibold capitalize">{emotion.label}</span>
                  ))}
                </div>
              </div>
              {session.recommendations?.[0]?.tracks?.length > 0 && (
                <p className="mt-4 border-t border-[#e3e2dc] pt-4 text-sm text-[#686860]">
                  {session.recommendations[0].tracks.length} recommended tracks · top match {session.recommendations[0].tracks[0].track_name}
                </p>
              )}
            </article>
          ))}
        </section>
      </div>
    </AppShell>
  );
}
