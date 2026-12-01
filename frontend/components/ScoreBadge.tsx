import { scoreTone } from "@/lib/format";

export function ScoreBadge({ score, label }: { score: number; label?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${scoreTone(score)}`}
    >
      {label ? <span className="font-normal opacity-70">{label}</span> : null}
      {Math.round(score)}/100
    </span>
  );
}