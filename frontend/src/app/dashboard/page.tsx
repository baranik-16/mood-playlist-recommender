"use client";

import { ArrowRight, Compass, Headphones, Sparkles } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { JourneyChart } from "@/components/JourneyChart";
import { api } from "@/lib/api";
import type { JourneyPoint, User } from "@/lib/types";

export default function DashboardPage() {
  const [user, setUser] = useState<User | null>(null);
  const [points, setPoints] = useState<JourneyPoint[]>([]);
  const [averages, setAverages] = useState<{v:number|null;a:number|null}>({v:null,a:null});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([api.me(), api.journey()])
      .then(([u, j]) => {
        if (!active) return;
        setUser(u);
        setPoints(j.points);
        setAverages({ v: j.average_valence, a: j.average_arousal });
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Could not load dashboard data");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl">
        <div className="flex flex-col justify-between gap-5 md:flex-row md:items-end">
          <div><p className="kicker">Your listening space</p><h1 className="mt-2 text-4xl font-semibold tracking-[-.05em]">Hi {user?.display_name?.split(" ")[0] ?? "there"}.</h1><p className="mt-2 text-[#6c6c64]">How you feel is one signal. What you want next matters too.</p></div>
          <Link href="/mood" className="primary flex w-fit items-center gap-2">Create playlist <ArrowRight size={17}/></Link>
        </div>

        {error && <p className="mt-5 rounded-xl bg-[#fff0ec] p-3 text-sm text-[#9f402c]">{error}</p>}

        <section className="mt-8 grid gap-4 md:grid-cols-3">
          <div className="card p-5"><span className="grid h-10 w-10 place-items-center rounded-2xl bg-[#eeebff]"><Sparkles size={18}/></span><p className="mt-5 text-sm text-[#77776f]">Mood sessions</p><p className="mt-1 text-3xl font-semibold">{points.length}</p></div>
          <div className="card p-5"><span className="grid h-10 w-10 place-items-center rounded-2xl bg-[#dff4e8]"><Compass size={18}/></span><p className="mt-5 text-sm text-[#77776f]">Average valence</p><p className="mt-1 text-3xl font-semibold">{averages.v == null ? "—" : `${Math.round(averages.v*100)}%`}</p></div>
          <div className="card p-5"><span className="grid h-10 w-10 place-items-center rounded-2xl bg-[#fff2c2]"><Headphones size={18}/></span><p className="mt-5 text-sm text-[#77776f]">Default discovery</p><p className="mt-1 text-3xl font-semibold">{user ? `${Math.round(user.exploration_default*100)}%` : "—"}</p></div>
        </section>

        <section className="card mt-5 p-6">
          <div className="flex items-end justify-between"><div><p className="kicker">Mood Journey</p><h2 className="mt-2 text-2xl font-semibold tracking-[-.04em]">How your emotional tone is moving</h2></div><Link href="/history" className="text-sm font-semibold text-[#5f52cd]">View history</Link></div>
          <div className="mt-5"><JourneyChart points={points}/></div>
        </section>

        <section className="mt-5 grid gap-4 lg:grid-cols-2">
          <Link href="/mood" className="card group p-6"><p className="kicker">Try a transition</p><h2 className="mt-3 text-2xl font-semibold tracking-[-.04em]">“I’m tense after a long day.”</h2><p className="mt-2 text-sm text-[#686860]">Move toward calm rather than simply matching the tension.</p><span className="mt-6 flex items-center gap-2 text-sm font-semibold">Start session <ArrowRight size={15} className="transition group-hover:translate-x-1"/></span></Link>
          <div className="card p-6"><p className="kicker">What the ranker uses</p><div className="mt-4 grid grid-cols-2 gap-3 text-sm">{["Mood similarity","Listening context","Taste profile","Discovery setting"].map((x,i)=><div key={x} className="rounded-2xl bg-[#f4f3ee] p-4"><b>{String(i+1).padStart(2,"0")}</b><p className="mt-2 text-[#66665f]">{x}</p></div>)}</div></div>
        </section>
      </div>
    </AppShell>
  );
}
