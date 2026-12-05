"use client";

import { useEffect, useMemo, useState } from "react";

import { FormField, inputClass } from "@/components/FormField";
import { MultiSelect } from "@/components/MultiSelect";
import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";
import { COUNTRY_CITIES, COUNTRY_LABELS, COUNTRY_OPTIONS, ETT_AGENCIES, ETT_AGENCY_LABELS } from "@/lib/constants";
import { formatDateTime } from "@/lib/format";
import type { CriteriaVersion, SearchConfig, SearchConfigDetail, SearchCriteria } from "@/lib/types";

function splitCsv(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

function parseSources(text: string): SearchCriteria["sources"] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [kind, identifier, company] = line.split(":").map((part) => part.trim());
      return { kind, identifier, company_name: company || null };
    })
    .filter((source) => source.kind && source.identifier);
}

function sourcesToText(sources: SearchCriteria["sources"]): string {
  return sources
    .map((source) => `${source.kind}:${source.identifier}${source.company_name ? `:${source.company_name}` : ""}`)
    .join("\n");
}

export default function CriteriaPage() {
  const [config, setConfig] = useState<SearchConfigDetail | null>(null);
  const [criteria, setCriteria] = useState<SearchCriteria | null>(null);
  const [versions, setVersions] = useState<CriteriaVersion[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [allCities, setAllCities] = useState(false);

  const cityOptions = useMemo(() => {
    const options = new Set<string>();
    for (const country of criteria?.countries ?? []) {
      for (const city of COUNTRY_CITIES[country] ?? []) options.add(city);
    }
    return Array.from(options);
  }, [criteria?.countries]);

  function updateCountries(next: string[]) {
    setCriteria((current) => {
      if (!current) return current;
      const options = Array.from(
        new Set(next.flatMap((country) => COUNTRY_CITIES[country] ?? [])),
      );
      return {
        ...current,
        countries: next,
        cities: allCities ? options : current.cities.filter((city) => options.includes(city)),
      };
    });
  }

  function toggleAllCities(checked: boolean) {
    setAllCities(checked);
    update("cities", checked ? cityOptions : []);
  }

  function updateCities(next: string[]) {
    setAllCities(cityOptions.length > 0 && next.length >= cityOptions.length);
    update("cities", next);
  }

  async function load() {
    try {
      let configs = await api<SearchConfig[]>("/search-configs");
      if (configs.length === 0) {
        await api<SearchConfigDetail>("/search-configs", {
          method: "POST",
          json: { name: "Recherche principale", description: "Profil créé automatiquement", criteria: {} },
        });
        configs = await api<SearchConfig[]>("/search-configs");
      }
      const active = configs.find((item) => item.is_active) ?? configs[0];
      const detail = await api<SearchConfigDetail>(`/search-configs/${active.id}`);
      setConfig(detail);
      setCriteria(detail.criteria);
      const options = new Set(
        (detail.criteria.countries ?? []).flatMap((country) => COUNTRY_CITIES[country] ?? []),
      );
      setAllCities(
        options.size > 0 &&
          (detail.criteria.cities ?? []).length >= options.size &&
          (detail.criteria.cities ?? []).every((city) => options.has(city)),
      );
      const history = await api<CriteriaVersion[]>(`/search-configs/${active.id}/versions`);
      setVersions(history);
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  function update<K extends keyof SearchCriteria>(key: K, value: SearchCriteria[K]) {
    setCriteria((current) => (current ? { ...current, [key]: value } : current));
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!config || !criteria) return;
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      await api<CriteriaVersion>(`/search-configs/${config.id}/criteria`, {
        method: "PUT",
        json: { criteria, change_reason: "Mise à jour depuis le tableau de bord" },
      });
      setMessage("Critères enregistrés en nouvelle version.");
      await load();
    } catch (err) {
      const apiError = err as ApiError;
      setError(
        Object.keys(apiError.fields ?? {}).length
          ? `${apiError.message} (${Object.entries(apiError.fields).map(([field, detail]) => `${field}: ${detail}`).join(", ")})`
          : apiError.message,
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Critères de recherche"
        description="Tout est modifiable sans code. Chaque modification crée une version horodatée."
        actions={
          config ? (
            <span className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-600">
              {config.name} · v{config.current_version}
            </span>
          ) : null
        }
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}
      {message ? (
        <p className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{message}</p>
      ) : null}

      {criteria ? (
        <form onSubmit={save} className="grid gap-5 lg:grid-cols-3">
          <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
            <h3 className="font-semibold text-ink">Périmètre</h3>
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField label="Pays" hint="Sélection multiple : les villes s'adaptent aux pays choisis.">
                <MultiSelect
                  options={COUNTRY_OPTIONS}
                  value={criteria.countries}
                  onChange={updateCountries}
                  labels={COUNTRY_LABELS}
                  placeholder="Choisir un ou plusieurs pays…"
                />
              </FormField>
              <div>
                <span className="mb-1 block text-sm font-medium text-slate-700">Villes</span>
                <label className="mb-1.5 flex cursor-pointer items-center gap-2 rounded-lg border border-brand-100 bg-brand-50/70 px-2.5 py-1.5 text-xs font-semibold text-brand-700">
                  <input
                    type="checkbox"
                    checked={allCities}
                    onChange={(event) => toggleAllCities(event.target.checked)}
                  />
                  Toutes les villes (1er choix)
                </label>
                {allCities ? (
                  <p className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-500">
                    {cityOptions.length} villes sélectionnées automatiquement selon les pays.
                  </p>
                ) : (
                  <MultiSelect
                    options={cityOptions}
                    value={criteria.cities}
                    onChange={updateCities}
                    placeholder="Choisir une ou plusieurs villes…"
                    addLabel="Ajouter une ville…"
                  />
                )}
                <span className="mt-1 block text-xs text-slate-400">
                  Décochez « Toutes les villes » pour choisir ville par ville.
                </span>
              </div>
              <FormField label="Intitulés de poste">
                <input className={inputClass} value={criteria.job_titles.join(", ")} onChange={(event) => update("job_titles", splitCsv(event.target.value))} />
              </FormField>
              <FormField label="Secteurs">
                <input className={inputClass} value={criteria.sectors.join(", ")} onChange={(event) => update("sectors", splitCsv(event.target.value))} />
              </FormField>
              <FormField label="Logiciels attendus">
                <input className={inputClass} value={criteria.software.join(", ")} onChange={(event) => update("software", splitCsv(event.target.value))} />
              </FormField>
            </div>

            <h3 className="pt-2 font-semibold text-ink">Seuils</h3>
            <div className="grid gap-4 sm:grid-cols-3">
              <FormField label="Score minimum">
                <input type="number" min={0} max={100} className={inputClass} value={criteria.min_match_score} onChange={(event) => update("min_match_score", Number(event.target.value))} />
              </FormField>
              <FormField label="Offres max / run">
                <input type="number" min={1} max={500} className={inputClass} value={criteria.max_jobs_per_run} onChange={(event) => update("max_jobs_per_run", Number(event.target.value))} />
              </FormField>
              <FormField label="Publiées depuis (jours)">
                <input type="number" min={1} max={365} className={inputClass} value={criteria.published_within_days} onChange={(event) => update("published_within_days", Number(event.target.value))} />
              </FormField>
              <FormField label="Expérience min (ans)">
                <input type="number" min={0} max={50} step="0.5" className={inputClass} value={criteria.experience_min_years} onChange={(event) => update("experience_min_years", Number(event.target.value))} />
              </FormField>
              <FormField label="Expérience max (ans)">
                <input type="number" min={0} max={50} step="0.5" className={inputClass} value={criteria.experience_max_years} onChange={(event) => update("experience_max_years", Number(event.target.value))} />
              </FormField>
              <FormField label="Français">
                <select className={inputClass} value={criteria.french_requirement} onChange={(event) => update("french_requirement", event.target.value as SearchCriteria["french_requirement"])}>
                  <option value="desired">Souhaité</option>
                  <option value="required">Obligatoire</option>
                  <option value="any">Indifférent</option>
                </select>
              </FormField>
            </div>

            <FormField
              label="Sources automatisées autorisées"
              hint="Une par ligne : kind:identifier[:nom]. Types acceptés : greenhouse, lever, recruitee, rss, francetravail, adzuna."
            >
              <textarea
                className={`${inputClass} min-h-24 font-mono text-xs`}
                value={sourcesToText(criteria.sources)}
                onChange={(event) => update("sources", parseSources(event.target.value))}
                placeholder={"greenhouse:acme:Acme Spain\nlever:acme\nrss:https://exemple.es/jobs.rss"}
              />
            </FormField>

            <FormField
              label="Agences d'intérim (ETT)"
              hint="Recherche assistée : l'app fournit la page officielle de l'agence, vous importez l'annonce. Aucun scraping."
            >
              <MultiSelect
                options={ETT_AGENCIES.map((item) => item.id)}
                value={criteria.agencies ?? []}
                onChange={(next) => update("agencies", next)}
                labels={ETT_AGENCY_LABELS}
                placeholder="Choisir une ou plusieurs agences…"
              />
            </FormField>

            <FormField label="Notes internes">
              <textarea className={`${inputClass} min-h-20`} value={criteria.notes} onChange={(event) => update("notes", event.target.value)} />
            </FormField>

            <button type="submit" disabled={busy} className="rounded-lg bg-brand-600 px-5 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
              {busy ? "Enregistrement…" : "Enregistrer une nouvelle version"}
            </button>
          </div>

          <aside className="space-y-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="font-semibold text-ink">Langues requises</h3>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                {criteria.languages.map((language) => (
                  <li key={language.language} className="flex items-center justify-between">
                    <span className="uppercase">{language.language}</span>
                    <span className="rounded border border-slate-200 px-2 py-0.5 text-xs">
                      {language.min_level}{language.required ? " · requis" : ""}
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="font-semibold text-ink">Versions</h3>
              {versions.length ? (
                <ul className="mt-3 space-y-2 text-xs text-slate-600">
                  {versions.slice(0, 8).map((version) => (
                    <li key={version.id} className="border-b border-slate-100 pb-2 last:border-0 last:pb-0">
                      <p className="font-semibold text-ink">v{version.version}</p>
                      <p className="text-slate-500">{formatDateTime(version.created_at)}</p>
                      {version.change_reason ? <p className="mt-0.5">{version.change_reason}</p> : null}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-3 text-xs text-slate-400">Aucune version enregistrée.</p>
              )}
            </div>
          </aside>
        </form>
      ) : (
        <p className="text-sm text-slate-500">Chargement des critères…</p>
      )}
    </>
  );
}