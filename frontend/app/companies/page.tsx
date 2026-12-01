"use client";

import { useCallback, useEffect, useState } from "react";

import { DataTable } from "@/components/DataTable";
import { FormField, inputClass } from "@/components/FormField";
import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";
import { COUNTRY_LABELS } from "@/lib/constants";
import { formatDate } from "@/lib/format";
import type { Company, Evidence, SearchConfig, SearchConfigDetail } from "@/lib/types";

const PLACEHOLDER_HOSTS = ["example.com", "example.es", "example.org", "example.net", "localhost"];

function isPlaceholderUrl(url: string | null | undefined): boolean {
  if (!url) return false;
  try {
    const host = (url.startsWith("http") ? new URL(url) : new URL(`http://${url}`)).hostname.toLowerCase();
    return PLACEHOLDER_HOSTS.some((item) => host === item || host.endsWith(`.${item}`)) ||
      host.endsWith(".invalid") || host.endsWith(".test") || host.endsWith(".local");
  } catch {
    return false;
  }
}

export default function CompaniesPage() {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [selected, setSelected] = useState<Company | null>(null);
  const [frenchOnly, setFrenchOnly] = useState(false);
  const [minConfidence, setMinConfidence] = useState(0);
  const [configId, setConfigId] = useState<string | null>(null);
  const [perimeter, setPerimeter] = useState<{ countries: string[]; cities: string[] }>({
    countries: [],
    cities: [],
  });
  const [error, setError] = useState<string | null>(null);
  const [claimType, setClaimType] = useState("client_reference");
  const [quote, setQuote] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!configId) return;
    try {
      const params = new URLSearchParams({ config_id: configId });
      if (frenchOnly) params.set("french_only", "true");
      if (minConfidence) params.set("min_confidence", String(minConfidence));
      const data = await api<Company[]>(`/companies?${params.toString()}`);
      setCompanies(data);
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }, [configId, frenchOnly, minConfidence]);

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

  async function open(company: Company) {
    try {
      const detail = await api<Company>(`/companies/${company.id}`);
      setSelected(detail);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  async function addEvidence(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    try {
      await api<Evidence>(`/companies/${selected.id}/evidence`, {
        method: "POST",
        json: { claim_type: claimType, quote, source_url: sourceUrl || null },
      });
      setQuote("");
      setSourceUrl("");
      await open(selected);
      await load();
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    if (!selected) return;
    setBusy(true);
    try {
      const updated = await api<Company>(`/companies/${selected.id}/verify`, { method: "POST" });
      setSelected(updated);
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
        title="Entreprises"
        description="Une entreprise n'est marquée francophone qu'avec une preuve sourcée et validée par vous."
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

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}

      <div className="mb-4 flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm">
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={frenchOnly} onChange={(event) => setFrenchOnly(event.target.checked)} />
          Francophones vérifiées uniquement
        </label>
        <label className="flex items-center gap-2">
          Confiance minimale
          <input type="range" min={0} max={100} step={10} value={minConfidence} onChange={(event) => setMinConfidence(Number(event.target.value))} />
          <span className="w-8 text-right font-mono text-xs">{minConfidence}</span>
        </label>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable columns={["Entreprise", "Ville", "Secteur", "Confiance", "Statut", ""]} empty={companies.length === 0}>
            {companies.map((company) => (
              <tr key={company.id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <p className="font-medium text-ink">{company.name}</p>
                  {company.french_speaking_flag ? <p className="text-xs text-emerald-700">Preuve francophone validée</p> : null}
                </td>
                <td className="px-4 py-3 text-slate-600">{company.city ?? "—"}</td>
                <td className="px-4 py-3 text-slate-600">{company.sector ?? "—"}</td>
                <td className="px-4 py-3">
                  <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs">{company.confidence}</span>
                </td>
                <td className="px-4 py-3 text-xs uppercase text-slate-500">{company.status}</td>
                <td className="px-4 py-3 text-right">
                  <button type="button" onClick={() => open(company)} className="text-xs font-semibold text-brand-600 hover:underline">
                    Détail
                  </button>
                </td>
              </tr>
            ))}
          </DataTable>
        </div>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Preuves</h3>
          {selected ? (
            <div className="mt-3 space-y-3">
              <div>
                <p className="font-medium text-ink">{selected.name}</p>
                <p className="text-xs text-slate-500">
                  {selected.city ?? "—"} · {selected.sector ?? "—"} · confiance {selected.confidence}
                </p>
                {selected.website && !isPlaceholderUrl(selected.website) ? (
                  <a href={selected.website} target="_blank" rel="noreferrer" className="text-xs text-brand-600 hover:underline">
                    Site web
                  </a>
                ) : null}
              </div>

              <div className="space-y-2">
                {selected.evidence?.length ? (
                  selected.evidence.map((item) => (
                    <div key={item.id} className="rounded-lg border border-slate-200 bg-slate-50 p-2 text-xs">
                      <p className="font-semibold uppercase text-slate-500">{item.claim_type}</p>
                      <p className="mt-1 text-slate-700">“{item.quote}”</p>
                      {item.source_url && !isPlaceholderUrl(item.source_url) ? (
                        <a href={item.source_url} target="_blank" rel="noreferrer" className="mt-1 block truncate text-brand-600 hover:underline">
                          {item.source_url}
                        </a>
                      ) : item.source_url ? (
                        <p className="mt-1 truncate text-slate-400">{item.source_url} (lien de démonstration ignoré)</p>
                      ) : null}
                      <p className="mt-1 text-slate-400">
                        {item.verified_at ? `Vérifiée le ${formatDate(item.verified_at)}` : "Non vérifiée"}
                      </p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-400">Aucune preuve. Ajoutez une citation sourcée.</p>
                )}
              </div>

              <form onSubmit={addEvidence} className="space-y-2 border-t border-slate-100 pt-3">
                <FormField label="Type de preuve">
                  <select className={inputClass} value={claimType} onChange={(event) => setClaimType(event.target.value)}>
                    <option value="job_offer">Offre d&apos;emploi</option>
                    <option value="client_reference">Référence client</option>
                    <option value="subsidiary">Filiale</option>
                    <option value="language_requirement">Exigence linguistique</option>
                    <option value="other">Autre</option>
                  </select>
                </FormField>
                <FormField label="Citation exacte">
                  <textarea required minLength={3} className={`${inputClass} min-h-16`} value={quote} onChange={(event) => setQuote(event.target.value)} />
                </FormField>
                <FormField label="URL source">
                  <input type="url" className={inputClass} value={sourceUrl} onChange={(event) => setSourceUrl(event.target.value)} />
                </FormField>
                <div className="flex gap-2">
                  <button type="submit" disabled={busy} className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
                    Ajouter
                  </button>
                  <button type="button" onClick={verify} disabled={busy || !selected.evidence?.length} className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 disabled:opacity-50">
                    Valider la preuve
                  </button>
                </div>
              </form>
            </div>
          ) : (
            <p className="mt-3 text-sm text-slate-400">Sélectionnez une entreprise pour voir ses preuves.</p>
          )}
        </aside>
      </div>
    </>
  );
}