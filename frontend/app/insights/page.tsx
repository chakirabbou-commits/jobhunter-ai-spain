"use client";

import { useCallback, useEffect, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";
import type { SearchConfig, SearchConfigDetail } from "@/lib/types";

interface SkillGap {
  skill: string;
  jobs: number;
}

interface SkillsGap {
  total_matches: number;
  coverage: number;
  known_skills: string[];
  gaps: SkillGap[];
}

export default function InsightsPage() {
  const [data, setData] = useState<SkillsGap | null>(null);
  const [configId, setConfigId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!configId) return;
    try {
      const result = await api<SkillsGap>(`/insights/skills-gap?config_id=${configId}`);
      setData(result);
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }, [configId]);

  useEffect(() => {
    async function loadConfig() {
      try {
        const configs = await api<SearchConfig[]>("/search-configs");
        const active = configs.find((item) => item.is_active) ?? configs[0];
        if (!active) return;
        await api<SearchConfigDetail>(`/search-configs/${active.id}`);
        setConfigId(active.id);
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
    return () => window.removeEventListener("focus", refresh);
  }, [load]);

  const maxJobs = data?.gaps.reduce((max, gap) => Math.max(max, gap.jobs), 0) ?? 1;

  return (
    <>
      <PageHeader
        title="Compétences"
        description="Analyse des compétences demandées par les offres que vous ne possédez pas encore. Calcul déterministe à partir de vos matchs."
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

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}

      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Offres analysées</p>
          <p className="mt-2 text-2xl font-bold text-ink">{data?.total_matches ?? 0}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Couverture des compétences</p>
          <p className="mt-2 text-2xl font-bold text-ink">{data?.coverage ?? 0}%</p>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-brand-500" style={{ width: `${Math.max(0, Math.min(100, data?.coverage ?? 0))}%` }} />
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Compétences maîtrisées</p>
          <p className="mt-2 text-2xl font-bold text-ink">{data?.known_skills.length ?? 0}</p>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Compétences à combler en priorité</h3>
          <p className="mt-1 text-xs text-slate-500">
            Triées par nombre d'offres qui les demandent. Priorité = fort impact sur votre score.
          </p>
          {data?.gaps.length ? (
            <ul className="mt-4 space-y-3">
              {data.gaps.map((gap) => (
                <li key={gap.skill}>
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-ink">{gap.skill}</span>
                    <span className="font-mono text-xs text-slate-500">{gap.jobs} offre(s)</span>
                  </div>
                  <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-amber-500" style={{ width: `${Math.round((gap.jobs / maxJobs) * 100)}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-slate-400">
              Aucun écart détecté pour l'instant. Lancez une recherche pour analyser vos offres.
            </p>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Compétences déjà présentes dans votre profil</h3>
          <div className="mt-3 flex flex-wrap gap-2">
            {data?.known_skills.length ? (
              data.known_skills.map((skill) => (
                <span key={skill} className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs text-emerald-700">
                  {skill}
                </span>
              ))
            ) : (
              <p className="text-sm text-slate-400">Importez votre CV pour détecter vos compétences.</p>
            )}
          </div>
        </section>
      </div>
    </>
  );
}