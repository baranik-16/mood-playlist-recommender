import type { JourneyPoint } from "@/lib/types";

export function JourneyChart({ points }: { points: JourneyPoint[] }) {
  if (points.length === 0) {
    return <div className="grid h-52 place-items-center rounded-2xl border border-dashed border-[#d8d7cf] text-sm text-[#77776f]">Your mood journey will appear here.</div>;
  }
  const width = 600;
  const height = 190;
  const x = (i: number) => (points.length === 1 ? width / 2 : (i / (points.length - 1)) * (width - 28) + 14);
  const y = (v: number) => height - 18 - v * (height - 36);
  const path = points.map((p, i) => `${i === 0 ? "M" : "L"} ${x(i)} ${y(p.valence)}`).join(" ");
  return (
    <div className="overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="h-52 min-w-[520px] w-full" role="img" aria-label="Mood valence over time">
        <line x1="0" y1={height / 2} x2={width} y2={height / 2} stroke="#deddd6" strokeDasharray="4 6" />
        <path d={path} fill="none" stroke="#6c5ce7" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        {points.map((p, i) => <circle key={p.session_id} cx={x(i)} cy={y(p.valence)} r="5" fill="#171713"><title>{p.dominant_emotion}</title></circle>)}
      </svg>
    </div>
  );
}
