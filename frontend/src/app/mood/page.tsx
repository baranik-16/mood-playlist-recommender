"use client";

import {
  ArrowRight,
  BedDouble,
  BookOpen,
  Briefcase,
  Car,
  Dumbbell,
  Footprints,
  Languages,
  Moon,
  PartyPopper,
  Sparkles,
  TrainFront,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { motion } from "motion/react";

import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";

const intents = [
  ["match", "Match my mood", "Stay close to how I feel now"],
  ["calm", "Calm me down", "Lower intensity and settle"],
  ["uplift", "Cheer me up", "Move toward a brighter tone"],
  ["energize", "Energize me", "Raise drive and momentum"],
  ["focus", "Help me focus", "Steady, low-distraction energy"],
  ["surprise", "Surprise me", "Nudge me somewhere unexpected"],
] as const;

const contexts = [
  ["general", "Anything", Sparkles],
  ["studying", "Studying", BookOpen],
  ["working", "Working", Briefcase],
  ["gym", "Gym", Dumbbell],
  ["driving", "Driving", Car],
  ["walking", "Walking", Footprints],
  ["relaxing", "Relaxing", Moon],
  ["party", "Party", PartyPopper],
  ["sleeping", "Sleeping", BedDouble],
  ["commute", "Commute", TrainFront],
] as const;

const languages = [
  ["auto", "Auto / my preferences"],
  ["english", "English"],
  ["tamil", "Tamil"],
  ["telugu", "Telugu"],
  ["hindi", "Hindi"],
] as const;

export default function MoodPage() {
  const router = useRouter();
  const [text, setText] = useState("");
  const [intent, setIntent] = useState("match");
  const [context, setContext] = useState("general");
  const [language, setLanguage] = useState("auto");
  const [preferredLanguages, setPreferredLanguages] = useState<string[]>([]);
  const [exploration, setExploration] = useState(35);
  const [count, setCount] = useState(12);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.me().then((user) => {
      setExploration(Math.round(user.exploration_default * 100));
      setPreferredLanguages(user.preferred_languages ?? []);
    }).catch(() => {});
  }, []);

  async function generate() {
    if (text.trim().length < 2) return;
    setLoading(true);
    setError("");
    try {
      const result = await api.generateRecommendations({
        text,
        context,
        transition_intent: intent,
        exploration: exploration / 100,
        count,
        language: language === "auto" ? null : language,
      });
      sessionStorage.setItem("last_recommendation", JSON.stringify(result));
      router.push("/recommendations");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate playlist");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AppShell>
      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="mx-auto max-w-5xl">
        <p className="kicker">New mood session</p>
        <h1 className="mt-2 max-w-3xl text-4xl font-semibold tracking-[-.05em] md:text-5xl">Tell the system where you are. Then choose where the music should take you.</h1>

        <section className="card mt-8 p-6 md:p-8">
          <label className="text-sm font-semibold">How are you feeling right now?</label>
          <textarea
            className="input mt-3 min-h-36 resize-none text-lg leading-7"
            maxLength={1200}
            placeholder="e.g. I’m feeling low today and I want to listen to some sad Tamil songs."
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="mt-2 flex flex-col justify-between gap-1 text-xs text-[#7b7b73] sm:flex-row">
            <span>Natural language works best—mixed emotions and language requests are fine.</span>
            <span>{text.length}/1200</span>
          </div>
          <div className="mt-4 rounded-2xl bg-[#f6f4ff] p-4 text-xs leading-5 text-[#5d55a9]">
            <b>Language-aware:</b> if you write “Tamil”, “Telugu”, “Hindi” or “English” in your request, that becomes a hard language filter for this playlist. Example: <i>“I want sad Tamil songs.”</i>
          </div>
        </section>

        <section className="mt-5">
          <p className="mb-3 text-sm font-semibold">How should the playlist affect you?</p>
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {intents.map(([value, title, copy]) => (
              <button key={value} onClick={() => setIntent(value)} className={`rounded-[20px] border p-4 text-left transition ${intent === value ? "border-[#6c5ce7] bg-[#eeebff]" : "border-[#deddd6] bg-white/80 hover:border-[#bcb9ad]"}`}>
                <b className="text-sm">{title}</b><p className="mt-1 text-xs leading-5 text-[#6e6e67]">{copy}</p>
              </button>
            ))}
          </div>
        </section>

        <section className="mt-6">
          <p className="mb-3 text-sm font-semibold">What are you doing?</p>
          <div className="flex flex-wrap gap-2">
            {contexts.map(([value, label, Icon]) => (
              <button key={value} onClick={() => setContext(value)} className={`flex items-center gap-2 rounded-full border px-4 py-2.5 text-sm ${context === value ? "border-[#171713] bg-[#171713] text-white" : "border-[#deddd6] bg-white"}`}>
                <Icon size={15} />{label}
              </button>
            ))}
          </div>
        </section>

        <section className="card mt-6 p-6">
          <div className="flex items-start gap-3">
            <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-[#efedff] text-[#6456d8]"><Languages size={17} /></div>
            <div>
              <p className="text-sm font-semibold">Music language</p>
              <p className="mt-1 text-xs leading-5 text-[#74746d]">
                Auto uses your saved language interests. Choosing a language here makes this session language-specific; a language written in the mood text has the highest priority.
              </p>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {languages.map(([value, label]) => (
              <button
                key={value}
                onClick={() => setLanguage(value)}
                className={`rounded-full border px-4 py-2.5 text-sm ${language === value ? "border-[#171713] bg-[#171713] text-white" : "border-[#deddd6] bg-white"}`}
              >
                {label}
              </button>
            ))}
          </div>
          {language === "auto" && preferredLanguages.length > 0 && (
            <p className="mt-3 text-xs text-[#686860]">
              Saved interests: <b className="capitalize">{preferredLanguages.join(", ")}</b>
            </p>
          )}
        </section>

        <section className="card mt-6 p-6">
          <div className="flex items-end justify-between"><div><p className="text-sm font-semibold">Familiar ↔ Discover</p><p className="mt-1 text-xs text-[#74746d]">Control exploration without changing your target mood.</p></div><b className="text-2xl">{exploration}%</b></div>
          <input aria-label="Discovery level" className="mt-5 w-full accent-[#6c5ce7]" type="range" min="0" max="100" value={exploration} onChange={(e) => setExploration(Number(e.target.value))} />
          <div className="mt-1 flex justify-between text-xs text-[#74746d]"><span>Familiar</span><span>Discover</span></div>
          <div className="mt-6 flex flex-col items-stretch justify-between gap-4 border-t border-[#e5e4dd] pt-5 sm:flex-row sm:items-center">
            <label className="text-sm font-medium">Playlist length <select className="ml-3 rounded-xl border border-[#deddd6] bg-white px-3 py-2" value={count} onChange={(e) => setCount(Number(e.target.value))}><option value={8}>8 tracks</option><option value={12}>12 tracks</option><option value={16}>16 tracks</option></select></label>
            <button onClick={generate} disabled={loading || text.trim().length < 2} className="primary flex items-center justify-center gap-2">{loading ? "Reading the mood…" : "Generate playlist"}<ArrowRight size={16} /></button>
          </div>
          {error && <p className="mt-4 rounded-xl bg-[#fff0ec] p-3 text-sm text-[#9f402c]">{error}</p>}
        </section>
      </motion.div>
    </AppShell>
  );
}
