"use client";

import { useEffect, useState } from "react";

import { FormField, inputClass } from "@/components/FormField";
import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";
import type { AgentSettings, LlmSettings, SourceSpec } from "@/lib/types";

export default function SettingsPage() {
  const [llm, setLlm] = useState<LlmSettings | null>(null);
  const [agents, setAgents] = useState<AgentSettings | null>(null);
  const [sources, setSources] = useState<SourceSpec[]>([]);
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [budget, setBudget] = useState("15");
  const [testResult, setTestResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const [llmData, agentData, sourceData] = await Promise.all([
        api<LlmSettings>("/settings/llm"),
        api<AgentSettings>("/settings/agents"),
        api<{ sources: SourceSpec[] }>("/sources"),
      ]);
      setLlm(llmData);
      setAgents(agentData);
      setSources(sourceData.sources);
      setModel(llmData.model);
      setBaseUrl(llmData.base_url ?? "");
      setBudget(String(llmData.monthly_budget_usd));
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function saveLlm(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const updated = await api<LlmSettings>("/settings/llm", {
        method: "PUT",
        json: {
          api_key: apiKey || null,
          model: model || null,
          base_url: baseUrl || null,
          monthly_budget_usd: Number(budget),
        },
      });
      setLlm(updated);
      setApiKey("");
      setMessage("Réglages LLM enregistrés. La clé est chiffrée côté serveur.");
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function testLlm() {
    setBusy(true);
    setTestResult(null);
    try {
      const result = await api<Record<string, unknown>>("/settings/llm/test", { method: "POST" });
      setTestResult(JSON.stringify(result, null, 2));
    } catch (err) {
      setTestResult((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function saveAgent(key: keyof AgentSettings, value: number) {
    if (!agents) return;
    setBusy(true);
    try {
      const updated = await api<AgentSettings>("/settings/agents", {
        method: "PUT",
        json: { [key]: value },
      });
      setAgents(updated);
      setMessage("Garde-fou mis à jour.");
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Réglages"
        description="La clé API reste côté serveur, chiffrée. Les garde-fous des agents sont modifiables sans code."
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}
      {message ? (
        <p className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{message}</p>
      ) : null}

      <div className="grid gap-5 lg:grid-cols-2">
        <form onSubmit={saveLlm} className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-ink">Fournisseur LLM</h3>
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs">
              mode : {llm?.mode ?? "—"}
            </span>
          </div>
          <p className="text-xs text-slate-500">
            Clé actuelle : <span className="font-mono">{llm?.api_key_masked ?? "non configurée"}</span>
          </p>
          <FormField label="Nouvelle clé API" hint="Laisser vide pour conserver la clé existante.">
            <input type="password" className={inputClass} value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="sk-…" />
          </FormField>
          <FormField label="Modèle">
            <input className={inputClass} value={model} onChange={(event) => setModel(event.target.value)} />
          </FormField>
          <FormField label="URL de base">
            <input className={inputClass} value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} />
          </FormField>
          <FormField label="Budget mensuel (USD)">
            <input type="number" min={0} max={1000} className={inputClass} value={budget} onChange={(event) => setBudget(event.target.value)} />
          </FormField>
          <div className="flex gap-2">
            <button type="submit" disabled={busy} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
              Enregistrer
            </button>
            <button type="button" onClick={testLlm} disabled={busy} className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50">
              Tester la connexion
            </button>
          </div>
          {testResult ? (
            <pre className="max-h-40 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{testResult}</pre>
          ) : null}
        </form>

        <div className="space-y-4">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="font-semibold text-ink">Garde-fous des agents</h3>
            {agents ? (
              <div className="mt-3 space-y-3 text-sm">
                {[
                  ["max_ats_cycles", "Cycles ATS maximum", 1, 5],
                  ["max_qc_retries", "Reprises Quality Controller", 0, 3],
                  ["ats_target_score", "Score ATS cible", 0, 100],
                  ["max_jobs_per_run", "Offres max par run", 1, 500],
                  ["max_documents_per_run", "Documents max par run", 1, 20],
                ].map(([key, label, min, max]) => (
                  <label key={String(key)} className="flex items-center justify-between gap-3">
                    <span className="text-slate-600">{label}</span>
                    <input
                      type="number"
                      min={Number(min)}
                      max={Number(max)}
                      defaultValue={agents[key as keyof AgentSettings] as number}
                      onBlur={(event) => void saveAgent(key as keyof AgentSettings, Number(event.target.value))}
                      className="w-24 rounded-lg border border-slate-300 px-2 py-1 text-right text-sm"
                    />
                  </label>
                ))}
                <p className="text-xs text-slate-400">
                  Mode LLM : <span className="font-mono">{agents.llm_mode}</span> (défini par l&apos;environnement serveur).
                </p>
              </div>
            ) : (
              <p className="mt-2 text-sm text-slate-400">Chargement…</p>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="font-semibold text-ink">Sources</h3>
            <ul className="mt-3 max-h-64 space-y-1 overflow-auto text-xs">
              {sources.map((source) => (
                <li key={source.key} className="flex items-center justify-between border-b border-slate-100 py-1.5 last:border-0">
                  <span className="text-slate-700">{source.label}</span>
                  <span className={`rounded-full px-2 py-0.5 ${source.automated ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                    {source.automated ? "automatisé" : "assisté"}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </>
  );
}