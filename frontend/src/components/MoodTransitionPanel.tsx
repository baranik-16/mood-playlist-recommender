import { ArrowDown, ArrowRight, ArrowUp, Compass, Target } from "lucide-react";

import { MoodMap } from "@/components/MoodMap";
import type { MoodPoint } from "@/lib/types";

function descriptor(value: number, kind: "valence" | "arousal") {
  if (kind === "valence") {
    if (value >= 0.72) return "Positive";
    if (value >= 0.55) return "Slightly positive";
    if (value >= 0.45) return "Balanced";
    if (value >= 0.28) return "Slightly negative";
    return "Negative";
  }
  if (value >= 0.76) return "High energy";
  if (value >= 0.58) return "Energised";
  if (value >= 0.42) return "Moderate";
  if (value >= 0.24) return "Calm";
  return "Very calm";
}

function deltaLabel(value: number, kind: "valence" | "arousal") {
  const magnitude = Math.round(Math.abs(value) * 100);
  if (magnitude <= 2) return kind === "valence" ? "Emotion tone stays steady" : "Energy stays steady";
  if (kind === "valence") return value > 0 ? `${magnitude} pts more positive` : `${magnitude} pts more negative`;
  return value > 0 ? `${magnitude} pts more energetic` : `${magnitude} pts calmer`;
}

function transitionSentence(source: MoodPoint, target: MoodPoint) {
  const dv = target.valence - source.valence;
  const da = target.arousal - source.arousal;
  const valenceText = Math.abs(dv) < 0.03 ? "roughly the same emotional tone" : dv > 0 ? "a more positive emotional tone" : "a more reflective emotional tone";
  const arousalText = Math.abs(da) < 0.03 ? "similar energy" : da > 0 ? "higher energy" : "lower, calmer energy";
  return `The playlist is being steered toward ${valenceText} with ${arousalText}.`;
}

function Metric({ title, value, kind }: { title: string; value: number; kind: "valence" | "arousal" }) {
  return (
    <div>
      <div className="flex items-center justify-between text-xs text-[#74746d]">
        <span>{title}</span>
        <b className="text-[#25251f]">{Math.round(value * 100)}%</b>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-[#ebeae4]">
        <div className="h-full rounded-full bg-[#6c5ce7]" style={{ width: `${Math.max(3, value * 100)}%` }} />
      </div>
      <p className="mt-1.5 text-[11px] font-medium text-[#6f6f68]">{descriptor(value, kind)}</p>
    </div>
  );
}

export function MoodTransitionPanel({
  source,
  target,
  context,
  intent,
}: {
  source: MoodPoint;
  target: MoodPoint;
  context: string;
  intent: string;
}) {
  const dv = target.valence - source.valence;
  const da = target.arousal - source.arousal;
  const EnergyIcon = da > 0.03 ? ArrowUp : da < -0.03 ? ArrowDown : ArrowRight;
  const ValenceIcon = dv > 0.03 ? ArrowUp : dv < -0.03 ? ArrowDown : ArrowRight;

  return (
    <section className="card overflow-hidden">
      <div className="border-b border-[#e5e4dd] px-5 py-4 md:px-6">
        <div className="flex flex-col justify-between gap-3 md:flex-row md:items-center">
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-2xl bg-[#eeebff] text-[#5e50d1]">
              <Compass size={17} />
            </div>
            <div>
              <p className="text-sm font-semibold">Mood transition</p>
              <p className="mt-0.5 text-xs text-[#73736c]">Current state → recommendation target</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 text-xs">
            <span className="rounded-full bg-[#f4f3ee] px-3 py-1.5 capitalize">Context: <b>{context}</b></span>
            <span className="rounded-full bg-[#eeebff] px-3 py-1.5 capitalize text-[#5546cf]">Goal: <b>{intent}</b></span>
          </div>
        </div>
      </div>

      <div className="grid gap-6 p-5 md:p-6 xl:grid-cols-[1.35fr_.8fr]">
        <MoodMap source={source} target={target} />

        <div className="flex flex-col gap-4">
          <div className="rounded-[20px] border border-[#e1e0d9] bg-[#faf9f5] p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[.12em] text-[#72726b]">
              <Target size={14} /> Transition summary
            </div>
            <p className="mt-3 text-sm leading-6 text-[#4f4f49]">{transitionSentence(source, target)}</p>
            <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-1">
              <div className="flex items-center gap-2 rounded-xl bg-white px-3 py-2.5 text-xs font-medium shadow-sm">
                <ValenceIcon size={14} className="text-[#6c5ce7]" />
                {deltaLabel(dv, "valence")}
              </div>
              <div className="flex items-center gap-2 rounded-xl bg-white px-3 py-2.5 text-xs font-medium shadow-sm">
                <EnergyIcon size={14} className="text-[#6c5ce7]" />
                {deltaLabel(da, "arousal")}
              </div>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
            <div className="rounded-[20px] border border-[#dfded7] bg-white p-4">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[.12em] text-[#77776f]">Current</p>
                  <p className="mt-1 text-sm font-semibold">How your input reads</p>
                </div>
                <span className="h-3 w-3 rounded-full bg-[#171713]" />
              </div>
              <div className="space-y-3">
                <Metric title="Valence" value={source.valence} kind="valence" />
                <Metric title="Energy" value={source.arousal} kind="arousal" />
              </div>
            </div>

            <div className="rounded-[20px] border border-[#dcd7ff] bg-[#f7f5ff] p-4">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[.12em] text-[#6456d8]">Target</p>
                  <p className="mt-1 text-sm font-semibold">Where the playlist aims</p>
                </div>
                <span className="h-3 w-3 rounded-full bg-[#6c5ce7]" />
              </div>
              <div className="space-y-3">
                <Metric title="Valence" value={target.valence} kind="valence" />
                <Metric title="Energy" value={target.arousal} kind="arousal" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
