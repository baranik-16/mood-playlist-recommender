import { ArrowRight, Compass, Headphones, Route, Sparkles } from "lucide-react";
import Link from "next/link";

import { Brand } from "@/components/Brand";

export default function LandingPage() {
  return (
    <main className="mx-auto max-w-7xl px-5 pb-20 md:px-8">
      <header className="flex items-center justify-between py-7"><Brand /><div className="flex gap-2"><Link className="secondary" href="/login">Log in</Link><Link className="primary" href="/signup">Get started</Link></div></header>
      <section className="grid min-h-[72vh] items-center gap-12 py-14 lg:grid-cols-[1.1fr_.9fr]">
        <div>
          <p className="kicker">Emotion-aware music discovery</p>
          <h1 className="mt-5 max-w-4xl text-5xl font-semibold leading-[.98] tracking-[-.06em] md:text-7xl">Music for where you are—and where you want to go.</h1>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-[#686860]">Describe how you feel, choose how you want the music to affect you, and get a playlist shaped by emotion, context, taste, and discovery.</p>
          <div className="mt-8 flex flex-wrap gap-3"><Link href="/signup" className="primary flex items-center gap-2">Create your first playlist <ArrowRight size={17} /></Link><Link href="/login" className="secondary">I already have an account</Link></div>
        </div>
        <div className="card relative min-h-[480px] overflow-hidden p-7">
          <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-[#eeebff]" />
          <div className="relative">
            <span className="rounded-full bg-[#dff4e8] px-3 py-1 text-xs font-bold">Mood transition</span>
            <p className="mt-8 text-sm text-[#77776f]">Right now</p><p className="mt-1 text-3xl font-semibold tracking-[-.04em]">Tired + relieved</p>
            <div className="my-7 h-px bg-[#deddd6]" />
            <p className="text-sm text-[#77776f]">You want to feel</p><p className="mt-1 text-3xl font-semibold tracking-[-.04em]">Calm, then uplifted</p>
            <div className="mt-10 space-y-3">
              {["Day by Day · Fiji Blue", "Ready Yet · Mokita", "For My Hand · Burna Boy feat. Ed Sheeran"].map((t, i) => <div className="flex items-center gap-3 rounded-2xl bg-[#f6f5f0] p-3" key={t}><span className="grid h-9 w-9 place-items-center rounded-xl bg-white text-xs font-bold">0{i+1}</span><span className="text-sm font-medium">{t}</span></div>)}
            </div>
          </div>
        </div>
      </section>
      <section className="grid gap-4 md:grid-cols-3">
        {[
          { Icon: Sparkles, title: "Mood intelligence", copy: "Multi-label emotion inference keeps the nuance instead of forcing one label." },
          { Icon: Route, title: "Mood transitions", copy: "Match your mood—or deliberately move toward calm, energy, focus, or uplift." },
          { Icon: Compass, title: "Taste + discovery", copy: "Control the balance between familiar music and songs outside your usual orbit." },
        ].map(({Icon,title,copy}) => <div key={title} className="card p-6"><Icon size={22}/><h2 className="mt-5 text-xl font-semibold tracking-[-.03em]">{title}</h2><p className="mt-2 text-sm leading-6 text-[#696961]">{copy}</p></div>)}
      </section>
    </main>
  );
}
