"use client";

import { useEffect, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { StatCard } from "@/components/StatCard";
import { api, type ApiError } from "@/lib/api";
import { percent } from "@/lib/format";
import type { DashboardStats } from "@/lib/types";

interface CostRow {
  agent: string;
  steps: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
}

interface CostsResponse {
  by_agent: CostRow[];
  total_tokens_in: number;
  total_tokens_out: number;
  recorded_cost_usd: number;
  note: string;
}

interface FunnelResponse {
  discovered: number;
  matched: number;
  shortlisted: number;
  documented: number;
  applied: number;
  answered: number;
}

interface TimeseriesPoint {
  date: string;
  jobs: number;
}

export default function ReportsPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [funnel, setFunnel] = useState<FunnelResponse | null>(null);
  const [costs, setCosts] = useState<CostsResponse | null>(null);
  const [series, setSeries] = useState<TimeseriesPoint[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api<DashboardStats>("/stats/dashboard"),
      api<FunnelResponse>("/stats/funnel"),
      api<CostsResponse>("/stats/costs"),
      api<TimeseriesPoint[]>("/stats/timeseries?days=30"),
    ])
      .then(([dashboard, funnelData, costsData, timeseries]) => {
        setStats(dashboard);
        setFunnel(funnelData);
        setCosts(costsData);
        setSeries(timeseries);
      })
      .catch((err: ApiError) => setError(err.message));
  }, []);

  const maxJobs = Math.max(1, ...series.map((point) => point.jobs));

  return (
    <>
      <PageHeader
        title="Rapports"
        description="Entonnoir de conversion, volume d'offres et coût par agent."
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="Découvertes" value={funnel?.discovered ?? 0} />
        <StatCard label="Matchées" value={funnel?.matched ?? 0} />
        <StatCard label="Présélectionnées" value={funnel?.shortlisted ?? 0} />
        <StatCard label="Réponses" value={funnel?.answered ?? 0} hint={`taux ${percent(stats?.response_rate ?? 0, 1)}`} />
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Offres découvertes (30 jours)</h3>
          {series.length ? (
            <div className="mt-4 flex h-40 items-end gap-1">
              {series.map((point) => (
                <div key={point.date} className="flex flex-1 flex-col items-center gap-1" title={`${point.date}: ${point.jobs}`}>
                  <div className="w-full rounded-t bg-brand-500" style={{ height: `${(point.jobs / maxJobs) * 100}%`, minHeight: 2 }} />
                  <span className="hidden text-[9px] text-slate-400 sm:block">{point.date.slice(5)}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-3 text-sm text-slate-400">Pas encore de données.</p>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Coûts</h3>
          <p className="mt-1 text-sm text-slate-600">
            {costs ? `${costs.total_tokens_in + costs.total_tokens_out} tokens · $${costs.recorded_cost_usd.toFixed(4)} enregistrés` : "Chargement…"}
          </p>
          <div className="mt-3 max-h-52 overflow-auto">
            <table className="min-w-full text-xs">
              <thead className="text-left uppercase text-slate-400">
                <tr>
                  <th className="py-1">Agent</th>
                  <th className="py-1 text-right">Étapes</th>
                  <th className="py-1 text-right">Tokens</th>
                  <th className="py-1 text-right">Coût estimé</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {costs?.by_agent.map((row) => (
                  <tr key={row.agent}>
                    <td className="py-1.5 text-slate-700">{row.agent}</td>
                    <td className="py-1.5 text-right text-slate-500">{row.steps}</td>
                    <td className="py-1.5 text-right text-slate-500">{row.tokens_in + row.tokens_out}</td>
                    <td className="py-1.5 text-right text-slate-500">${row.cost_usd.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {costs ? <p className="mt-2 text-[11px] text-slate-400">{costs.note}</p> : null}
        </section>
      </div>

      <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="font-semibold text-ink">Entonnoir</h3>
        <div className="mt-3 space-y-2">
          {funnel
            ? Object.entries(funnel).map(([key, value]) => {
                const total = Math.max(1, funnel.discovered);
                return (
                  <div key={key} className="flex items-center gap-3">
                    <span className="w-28 text-xs capitalize text-slate-500">{key}</span>
                    <div className="h-3 flex-1 overflow-hidden rounded-full bg-slate-100">
                      <div className="h-full rounded-full bg-brand-500" style={{ width: `${Math.min(100, (value / total) * 100)}%` }} />
                    </div>
                    <span className="w-10 text-right font-mono text-xs text-slate-600">{value}</span>
                  </div>
                );
              })
            : null}
        </div>
      </section>
    </>
  );
}