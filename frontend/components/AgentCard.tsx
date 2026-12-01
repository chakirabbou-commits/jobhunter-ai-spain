export function AgentCard({
  name,
  role,
  deterministic = false,
  description,
}: {
  name: string;
  role: string;
  deterministic?: boolean;
  description: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-ink">{name}</h3>
          <p className="text-xs uppercase tracking-wide text-brand-600">{role}</p>
        </div>
        <span
          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
            deterministic
              ? "border-emerald-200 bg-emerald-50 text-emerald-700"
              : "border-violet-200 bg-violet-50 text-violet-700"
          }`}
        >
          {deterministic ? "CODE" : "LLM + CODE"}
        </span>
      </div>
      <p className="mt-3 text-sm leading-relaxed text-slate-600">{description}</p>
    </div>
  );
}