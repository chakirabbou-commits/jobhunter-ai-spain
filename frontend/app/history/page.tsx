"use client";

import { useEffect, useState } from "react";

import { DataTable } from "@/components/DataTable";
import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";
import { formatDateTime, statusLabel } from "@/lib/format";
import type { AgentRun, RunDetail } from "@/lib/types";

export default function HistoryPage() {
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [selected, setSelected] = useState<RunDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setRuns(await api<AgentRun[]>("/runs?limit=100"));
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function open(run: AgentRun) {
    try {
      setSelected(await api<RunDetail>(`/runs/${run.id}`));
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  async function cancel(run: AgentRun) {
    try {
      await api(`/runs/${run.id}/cancel`, { method: "POST" });
      await load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  return (
    <>
      <PageHeader
        title="Historique des runs"
        description="Chaque étape d'agent est tracée : statut, tokens, latence et erreurs."
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable columns={["Workflow", "Statut", "Démarré", "Tokens", "Coût", ""]} empty={runs.length === 0}>
            {runs.map((run) => (
              <tr key={run.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium text-ink">
                  {run.workflow === "full_search" ? "Recherche complète" : "Analyse CV"}
                </td>
                <td className="px-4 py-3 text-xs">{statusLabel(run.status)}</td>
                <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(run.started_at)}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{run.tokens_in + run.tokens_out}</td>
                <td className="px-4 py-3 text-xs text-slate-600">${run.cost_usd.toFixed(4)}</td>
                <td className="px-4 py-3 text-right">
                  <div className="flex justify-end gap-2 text-xs">
                    <button type="button" onClick={() => void open(run)} className="font-semibold text-brand-600 hover:underline">
                      Détail
                    </button>
                    {["pending", "running"].includes(run.status) ? (
                      <button type="button" onClick={() => void cancel(run)} className="text-rose-600 hover:underline">
                        Annuler
                      </button>
                    ) : null}
                  </div>
                </td>
              </tr>
            ))}
          </DataTable>
        </div>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Étapes</h3>
          {selected ? (
            <div className="mt-3 space-y-3">
              <p className="text-xs text-slate-500">
                {selected.workflow} · {statusLabel(selected.status)} · {selected.llm_calls} appels LLM
              </p>
              {selected.error ? (
                <p className="rounded-lg border border-rose-200 bg-rose-50 p-2 text-xs text-rose-700">{selected.error}</p>
              ) : null}
              <ul className="space-y-2">
                {selected.steps.map((step) => (
                  <li key={step.id} className="rounded-lg border border-slate-200 p-2 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-ink">{step.agent}</span>
                      <span className="text-slate-500">cycle {step.cycle}</span>
                    </div>
                    <p className="mt-1 text-slate-500">
                      {statusLabel(step.status)} · {step.tokens_in + step.tokens_out} tokens
                      {step.latency_ms !== null ? ` · ${step.latency_ms} ms` : ""}
                    </p>
                    {step.error ? <p className="mt-1 text-rose-600">{step.error}</p> : null}
                  </li>
                ))}
              </ul>
              <div>
                <p className="text-xs font-semibold uppercase text-slate-500">Résumé</p>
                <pre className="mt-1 max-h-48 overflow-auto rounded bg-slate-50 p-2 text-[11px] text-slate-600">
                  {JSON.stringify(selected.output_summary, null, 2)}
                </pre>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-sm text-slate-400">Sélectionnez un run.</p>
          )}
        </aside>
      </div>
    </>
  );
}