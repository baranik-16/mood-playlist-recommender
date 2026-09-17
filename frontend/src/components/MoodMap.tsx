import type { MoodPoint } from "@/lib/types";

const clamp = (value: number) => Math.min(94, Math.max(6, value * 100));

function labelForValence(value: number) {
  if (value >= 0.72) return "positive";
  if (value >= 0.55) return "slightly positive";
  if (value >= 0.45) return "balanced";
  if (value >= 0.28) return "slightly negative";
  return "negative";
}

function labelForArousal(value: number) {
  if (value >= 0.76) return "high energy";
  if (value >= 0.58) return "energised";
  if (value >= 0.42) return "moderate energy";
  if (value >= 0.24) return "calm";
  return "very calm";
}

export function MoodMap({ source, target }: { source: MoodPoint; target?: MoodPoint }) {
  const sourceX = clamp(source.valence);
  const sourceY = 100 - clamp(source.arousal);
  const targetX = target ? clamp(target.valence) : sourceX;
  const targetY = target ? 100 - clamp(target.arousal) : sourceY;

  return (
    <div className="relative aspect-[16/10] min-h-[280px] overflow-hidden rounded-[24px] border border-[#deddd6] bg-white">
      <div className="absolute inset-0 grid grid-cols-2 grid-rows-2">
        <div className="bg-[#fff4f1]" />
        <div className="bg-[#fff9df]" />
        <div className="bg-[#f3f5ff]" />
        <div className="bg-[#edf8f1]" />
      </div>

      <div className="absolute inset-x-0 top-1/2 h-px bg-[#cfcfc7]" />
      <div className="absolute inset-y-0 left-1/2 w-px bg-[#cfcfc7]" />
      <div className="absolute left-1/4 top-0 h-full w-px border-l border-dashed border-[#e6e5df]" />
      <div className="absolute left-3/4 top-0 h-full w-px border-l border-dashed border-[#e6e5df]" />
      <div className="absolute left-0 top-1/4 h-px w-full border-t border-dashed border-[#e6e5df]" />
      <div className="absolute left-0 top-3/4 h-px w-full border-t border-dashed border-[#e6e5df]" />

      <span className="absolute left-4 top-4 rounded-full bg-white/80 px-2.5 py-1 text-[11px] font-semibold text-[#7b5d55] shadow-sm">Intense / negative</span>
      <span className="absolute right-4 top-4 rounded-full bg-white/80 px-2.5 py-1 text-[11px] font-semibold text-[#806f37] shadow-sm">Intense / positive</span>
      <span className="absolute bottom-4 left-4 rounded-full bg-white/80 px-2.5 py-1 text-[11px] font-semibold text-[#5e6490] shadow-sm">Calm / negative</span>
      <span className="absolute bottom-4 right-4 rounded-full bg-white/80 px-2.5 py-1 text-[11px] font-semibold text-[#4e7a5c] shadow-sm">Calm / positive</span>

      <span className="absolute left-1/2 top-2 -translate-x-1/2 text-[10px] font-semibold uppercase tracking-[.13em] text-[#77776f]">Higher energy</span>
      <span className="absolute bottom-2 left-1/2 -translate-x-1/2 text-[10px] font-semibold uppercase tracking-[.13em] text-[#77776f]">Lower energy</span>
      <span className="absolute bottom-1/2 left-2 -translate-y-1/2 -rotate-90 text-[10px] font-semibold uppercase tracking-[.13em] text-[#77776f]">Negative</span>
      <span className="absolute bottom-1/2 right-2 translate-y-1/2 rotate-90 text-[10px] font-semibold uppercase tracking-[.13em] text-[#77776f]">Positive</span>

      {target && (
        <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <marker id="mood-arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
              <path d="M0,0 L7,3.5 L0,7 Z" fill="#6c5ce7" />
            </marker>
          </defs>
          <line
            x1={sourceX}
            y1={sourceY}
            x2={targetX}
            y2={targetY}
            stroke="#6c5ce7"
            strokeWidth="1.35"
            strokeDasharray="3 2.5"
            markerEnd="url(#mood-arrow)"
            opacity="0.8"
          />
        </svg>
      )}

      <div
        className="absolute z-10 -translate-x-1/2 -translate-y-1/2"
        style={{ left: `${sourceX}%`, top: `${sourceY}%` }}
      >
        <div className="grid h-5 w-5 place-items-center rounded-full border-[4px] border-white bg-[#171713] shadow-[0_3px_14px_rgba(0,0,0,.22)]" />
        <div className="absolute left-1/2 top-6 -translate-x-1/2 whitespace-nowrap rounded-lg bg-[#171713] px-2 py-1 text-[10px] font-semibold text-white shadow">
          Current
        </div>
      </div>

      {target && (
        <div
          className="absolute z-10 -translate-x-1/2 -translate-y-1/2"
          style={{ left: `${targetX}%`, top: `${targetY}%` }}
        >
          <div className="grid h-6 w-6 place-items-center rounded-full border-[5px] border-white bg-[#6c5ce7] shadow-[0_3px_16px_rgba(108,92,231,.35)]" />
          <div className="absolute bottom-7 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-lg bg-[#6c5ce7] px-2 py-1 text-[10px] font-semibold text-white shadow">
            Target
          </div>
        </div>
      )}

      <div className="absolute bottom-3 left-1/2 hidden -translate-x-1/2 items-center gap-3 rounded-full border border-[#deddd6] bg-white/90 px-3 py-1.5 text-[10px] text-[#6e6e67] shadow-sm md:flex">
        <span>{labelForValence(source.valence)}</span>
        <span className="h-1 w-1 rounded-full bg-[#b6b5ad]" />
        <span>{labelForArousal(source.arousal)}</span>
      </div>
    </div>
  );
}
