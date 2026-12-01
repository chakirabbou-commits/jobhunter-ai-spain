"use client";

import { useCallback, useEffect, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { ScoreBadge } from "@/components/ScoreBadge";
import { api, type ApiError } from "@/lib/api";
import { COUNTRY_LABELS } from "@/lib/constants";
import type { MatchWithJob, SearchConfig, SearchConfigDetail } from "@/lib/types";

const DIMENSIONS: Array<[string, string]> = [
  ["experience", "Expérience"],
  ["skills", "Compétences"],
  ["languages", "Langues"],
  ["software", "Logiciels"],
  ["seniority", "Séniorité"],
  ["sector", "Secteur"],
];

export default function MatchesPage() {
  const [matches, setMatches] = useState<MatchWithJob[]>([]);
  const [minScore, setMinScore] = useState(65);
  const [configId, setConfigId] = useState<string | null>(null);
  const [perimeter, setPerimeter] = useState<{ countries: string[]; cities: string[] }>({
    countries: [],
    cities: [],
  });
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!configId) return;
    try {
      const params = new URLSearchParams({
        min_score: String(minScore),
        limit: "100",
        config_id: configId,
        recompute: "true",
      });
      const data = await api<MatchWithJob[]>(`/jobs/matches?${params.toString()}`);
      setMatches(data);
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }, [configId, minScore]);

  useEffect(() => {
    async function loadConfig() {
      try {
        const configs = await api<SearchConfig[]>("/search-configs");
        const active = configs.find((item) => item.is_active) ?? configs[0];
        if (!active) return;
        const detail = await api<SearchConfigDetail>(`/search-configs/${active.id}`);
        setConfigId(active.id);
        setPerimeter({
          countries: detail.criteria.countries,
          cities: detail.criteria.cities,
        });
      } catch (err) {
        setError((err as ApiError).message);
      }
    }
    void loadConfig();
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    function refresh() {
      void load();
    }
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [load]);

  return (
    <>
      <PageHeader
        title="Matching"
        description="Le score est calculé par code, jamais par le LLM. Le LLM ne fournit que l'explication."
        actions={
          <button
            type="button"
            onClick={() => void load()}
            className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
          >
            Actualiser
          </button>
        }
      />

      <div className="mb-4 rounded-xl border border-brand-100 bg-brand-50/50 px-4 py-3 text-xs text-slate-600">
        <p className="font-semibold text-ink">Périmètre appliqué (issu des critères)</p>
        <p className="mt-1">
          Pays :{" "}
          <span className="font-medium">
            {perimeter.countries.map((code) => COUNTRY_LABELS[code] ?? code).join(", ") || "—"}
          </span>
          {" "}· Villes :{" "}
          <span className="font-medium">
            {perimeter.cities.length
              ? `${perimeter.cities.slice(0, 8).join(", ")}${
                  perimeter.cities.length > 8 ? ` (+${perimeter.cities.length - 8})` : ""
                }`
              : "toutes"}
          </span>
        </p>
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm">
        <span className="font-medium text-slate-700">Score minimum</span>
        <input type="range" min={0} max={100} step={5} value={minScore} onChange={(event) => setMinScore(Number(event.target.value))} />
        <span className="w-10 text-right font-mono text-xs">{minScore}</span>
      </div>

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}

      {matches.length === 0 ? (
        <p className="rounded-xl border border-slate-200 bg-white px-4 py-8 text-center text-sm text-slate-400">
          Aucun match au-dessus de ce seuil. Lancez une recherche ou baissez le seuil.
        </p>
      ) : (
        <div className="space-y-4">
          {matches.map(({ match, job }) => (
            <article key={match.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-base font-semibold text-ink">{job.title}</h3>
                  <p className="text-sm text-slate-600">
                    {job.company_name_raw} · {job.city ?? "—"} · {job.source}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Recommandation : <span className="font-medium">{match.recommendation ?? "—"}</span>
                    {job.french_required ? " · français requis" : job.french_desired ? " · français souhaité" : ""}
                  </p>
                </div>
                <ScoreBadge score={match.score} />
              </div>

              <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {DIMENSIONS.map(([key, label]) => {
                  const value = match.subscores[key] ?? 0;
                  return (
                    <div key={key}>
                      <div className="flex items-center justify-between text-xs text-slate-600">
                        <span>{label}</span>
                        <span className="font-mono">{Math.round(value)}</span>
                      </div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
                        <div className="h-full rounded-full bg-brand-500" style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>

              {match.rationale ? <p className="mt-4 text-sm leading-relaxed text-slate-600">{match.rationale}</p> : null}

              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <p className="text-xs font-semibold uppercase text-emerald-700">Points forts</p>
                  <ul className="mt-1 list-disc pl-4 text-xs text-slate-600">
                    {match.strengths.length ? match.strengths.map((item) => <li key={item}>{item}</li>) : <li>Aucun point fort détecté.</li>}
                  </ul>
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase text-amber-700">Points à combler</p>
                  <ul className="mt-1 list-disc pl-4 text-xs text-slate-600">
                    {match.missing_skills.length ? match.missing_skills.map((item) => <li key={item}>{item}</li>) : <li>Aucune compétence clé manquante.</li>}
                  </ul>
                </div>
              </div>

              <a href={job.source_url} target="_blank" rel="noreferrer" className="mt-3 inline-block text-xs font-semibold text-brand-600 hover:underline">
                Ouvrir l&apos;annonce
              </a>
            </article>
          ))}
        </div>
      )}
    </>
  );
}