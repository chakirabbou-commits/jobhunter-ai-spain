"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { ScoreBadge } from "@/components/ScoreBadge";
import { StatCard } from "@/components/StatCard";
import { api, type ApiError } from "@/lib/api";
import { formatDateTime, percent } from "@/lib/format";
import type { AgentRun, DashboardStats, Profile } from "@/lib/types";

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [hasProfile, setHasProfile] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [dashboard, history] = await Promise.all([
        api<DashboardStats>("/stats/dashboard"),
        api<AgentRun[]>("/runs?limit=5"),
      ]);
      setStats(dashboard);
      setRuns(history);
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }

    try {
      await api<Profile>("/profile");
      setHasProfile(true);
    } catch {
      setHasProfile(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function launchSearch() {
    setBusy(true);
    setError(null);
    try {
      await api("/runs", { method: "POST", json: { workflow: "full_search" } });
      await load();
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Tableau de bord"
        description="Vue d'ensemble de votre recherche : offres, compatibilité, documents et candidatures."
        actions={
          <button
            type="button"
            onClick={launchSearch}
            disabled={busy || hasProfile === false}
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            title={hasProfile === false ? "Importez d'abord un CV" : undefined}
          >
            {busy ? "Lancement…" : "Lancer une recherche"}
          </button>
        }
      />

      {error ? (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      ) : null}

      {hasProfile === false ? (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Aucun profil actif. <Link className="font-semibold underline" href="/cv">Importez votre CV</Link>{" "}
          avant de lancer une recherche.
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 2xl:grid-cols-6">
        <StatCard label="Offres trouvées" value={stats?.jobs_found ?? 0} />
        <StatCard label="Compatibles" value={stats?.jobs_compatible ?? 0} hint="score ≥ 65" />
        <StatCard label="Entreprises" value={stats?.companies_identified ?? 0} hint="francophones vérifiées" />
        <StatCard label="CV générés" value={stats?.cv_generated ?? 0} />
        <StatCard label="Lettres" value={stats?.letters_prepared ?? 0} />
        <StatCard label="Taux de réponse" value={percent(stats?.response_rate ?? 0, 1)} hint={`${stats?.applications_answered ?? 0} réponses`} />
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-semibold text-ink">Meilleurs matches</h3>
            <Link href="/matches" className="text-xs font-semibold text-brand-600 hover:underline">
              Tout voir
            </Link>
          </div>
          {stats?.best_matches?.length ? (
            <ul className="space-y-3">
              {stats.best_matches.map((match) => (
                <li key={match.id} className="flex items-start justify-between gap-3 border-b border-slate-100 pb-3 last:border-0 last:pb-0">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">{match.rationale?.slice(0, 90) || "Match calculé"}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      Compétences {Math.round(match.subscores.skills ?? 0)} · Langues {Math.round(match.subscores.languages ?? 0)}
                    </p>
                  </div>
                  <ScoreBadge score={match.score} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-400">Aucun match pour le moment. Lancez une recherche.</p>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-semibold text-ink">Derniers runs</h3>
            <Link href="/history" className="text-xs font-semibold text-brand-600 hover:underline">
              Historique
            </Link>
          </div>
          {runs.length ? (
            <ul className="space-y-3">
              {runs.map((run) => (
                <li key={run.id} className="flex items-start justify-between gap-3 border-b border-slate-100 pb-3 last:border-0 last:pb-0">
                  <div>
                    <p className="text-sm font-medium text-ink">{run.workflow === "full_search" ? "Recherche complète" : "Analyse CV"}</p>
                    <p className="mt-1 text-xs text-slate-500">{formatDateTime(run.started_at)}</p>
                  </div>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                    {run.status}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-400">Aucun run enregistré.</p>
          )}
        </section>
      </div>

      <section className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="font-semibold text-ink">Garde-fous actifs</h3>
        <ul className="mt-3 grid gap-2 text-sm text-slate-600 sm:grid-cols-2">
          <li>✓ Scoring déterministe (le LLM ne calcule pas les scores)</li>
          <li>✓ Aucune candidature envoyée automatiquement</li>
          <li>✓ ATS limité à 3 cycles, score interne estimé</li>
          <li>✓ « Francophone » uniquement avec preuve sourcée</li>
        </ul>
      </section>
    </>
  );
}