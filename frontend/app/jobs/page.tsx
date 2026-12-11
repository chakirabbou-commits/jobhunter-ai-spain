"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { DataTable } from "@/components/DataTable";
import { FormField, inputClass } from "@/components/FormField";
import { MultiSelect } from "@/components/MultiSelect";
import { PageHeader } from "@/components/PageHeader";
import { ScoreBadge } from "@/components/ScoreBadge";
import { api, type ApiError } from "@/lib/api";
import { COUNTRY_CITIES, COUNTRY_LABELS, ETT_AGENCY_LABELS } from "@/lib/constants";
import { formatDate, formatMoney } from "@/lib/format";
import type { AgentRun, Job, MatchWithJob, RunDetail, SearchConfig, SearchConfigDetail, SearchCriteria, SearchUrl } from "@/lib/types";

interface PreparedJob {
  run_id: string;
  job_id: string;
  score: number;
  recommendation: string | null;
  documents: Array<{
    id: string;
    kind: string;
    language: string;
    version: number;
    format: string;
    ats_score: number | null;
  }>;
}

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [urls, setUrls] = useState<SearchUrl[]>([]);
  const [ettUrls, setEttUrls] = useState<SearchUrl[]>([]);
  const [configId, setConfigId] = useState<string | null>(null);
  const [criteria, setCriteria] = useState<SearchCriteria | null>(null);
  const [selectedCities, setSelectedCities] = useState<string[]>([]);
  const [selectedCountries, setSelectedCountries] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [frenchOnly, setFrenchOnly] = useState(false);
  const [includeRemote, setIncludeRemote] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [searching, setSearching] = useState(false);
  const [searchStatus, setSearchStatus] = useState<string | null>(null);
  const [preparingId, setPreparingId] = useState<string | null>(null);
  const [prepared, setPrepared] = useState<Record<string, PreparedJob>>({});
  const [languageJob, setLanguageJob] = useState<Job | null>(null);
  const [languageSelection, setLanguageSelection] = useState({ fr: true, es: true, en: true });
  const [interview, setInterview] = useState<{ job: Job; questions: Array<{ question: string; why: string; tip: string }> } | null>(null);
  const [interviewBusy, setInterviewBusy] = useState<string | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [matchScores, setMatchScores] = useState<Record<string, { score: number; recommendation: string | null }>>({});
  const autoRan = useRef(false);
  const [form, setForm] = useState({
    source_url: "",
    title: "",
    company_name: "",
    city: "",
    description: "",
  });

  const cityOptions = useMemo(() => {
    const options = new Set<string>();
    for (const country of selectedCountries) {
      for (const city of COUNTRY_CITIES[country] ?? []) options.add(city);
    }
    return Array.from(options);
  }, [selectedCountries]);

  const rankedJobs = useMemo(
    () =>
      [...jobs].sort(
        (a, b) => (matchScores[b.id]?.score ?? -1) - (matchScores[a.id]?.score ?? -1),
      ),
    [jobs, matchScores],
  );

  useEffect(() => {
    async function loadConfig() {
      try {
        const configs = await api<SearchConfig[]>("/search-configs");
        const active = configs.find((item) => item.is_active) ?? configs[0];
        if (!active) return;
        const detail = await api<SearchConfigDetail>(`/search-configs/${active.id}`);
        setConfigId(active.id);
        setCriteria(detail.criteria);
        setSelectedCountries(detail.criteria.countries);
        setSelectedCities(detail.criteria.cities);
        if (detail.criteria.french_requirement === "required") setFrenchOnly(true);
      } catch (err) {
        setError((err as ApiError).message);
      }
    }
    void loadConfig();
  }, []);

  const loadJobs = useCallback(async () => {
    if (!configId) return;
    const params = new URLSearchParams({ limit: "200", include_remote: String(includeRemote) });
    params.set("config_id", configId);
    params.set("countries", selectedCountries.join(","));
    params.set("cities", selectedCities.length ? selectedCities.join(",") : "*");
    if (query) params.set("q", query);
    if (frenchOnly) params.set("french_only", "true");
    try {
      setJobs(await api<Job[]>(`/jobs?${params.toString()}`));
      setLastUpdated(new Date());
      setError(null);
      try {
        const matches = await api<MatchWithJob[]>(
          `/jobs/matches?min_score=0&limit=200&recompute=true&config_id=${configId}`,
        );
        const map: Record<string, { score: number; recommendation: string | null }> = {};
        for (const item of matches) {
          map[item.job.id] = { score: item.match.score, recommendation: item.match.recommendation };
        }
        setMatchScores(map);
      } catch {
        /* les scores sont optionnels : la liste reste affichée */
      }
    } catch (err) {
      setError((err as ApiError).message);
    }
  }, [configId, selectedCountries, selectedCities, query, frenchOnly, includeRemote]);

  const loadUrls = useCallback(async () => {
    try {
      const response = await api<{ urls: SearchUrl[] }>(
        `/sources/search-urls?q=${encodeURIComponent(query || "financial accountant")}${
          selectedCities[0] ? `&city=${encodeURIComponent(selectedCities[0])}` : ""
        }`,
      );
      setUrls(response.urls);
    } catch {
      /* confort, pas bloquant */
    }
  }, [query, selectedCities]);

  const loadEttUrls = useCallback(async () => {
    const agencies = criteria?.agencies ?? [];
    if (agencies.length === 0) {
      setEttUrls([]);
      return;
    }
    try {
      const response = await api<{ urls: SearchUrl[] }>(
        `/sources/search-urls?q=${encodeURIComponent(query || "financial accountant")}${
          selectedCities[0] ? `&city=${encodeURIComponent(selectedCities[0])}` : ""
        }&category=ett&platforms=${encodeURIComponent(agencies.join(","))}`,
      );
      setEttUrls(response.urls);
    } catch {
      /* confort, pas bloquant */
    }
  }, [query, selectedCities, criteria?.agencies]);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs]);

  useEffect(() => {
    void loadUrls();
  }, [loadUrls]);

  useEffect(() => {
    void loadEttUrls();
  }, [loadEttUrls]);

  useEffect(() => {
    function refresh() {
      void loadJobs();
    }
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [loadJobs]);

  // Auto-actualisation : recharge la liste toutes les minutes.
  useEffect(() => {
    const id = setInterval(() => {
      void loadJobs();
    }, 60_000);
    return () => clearInterval(id);
  }, [loadJobs]);

  // Au premier affichage : relance une recherche si les données sont anciennes (> 30 min).
  useEffect(() => {
    if (!configId || autoRan.current) return;
    autoRan.current = true;
    void (async () => {
      try {
        const runs = await api<AgentRun[]>("/runs?limit=1");
        const last = runs[0];
        const stale =
          !last || Date.now() - new Date(last.started_at).getTime() > 30 * 60 * 1000;
        if (stale) await runSearch();
      } catch {
        /* silencieux : pas bloquant */
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [configId]);

  async function importJob(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api<Job>("/jobs/import", {
        method: "POST",
        json: {
          source: "manual",
          source_url: form.source_url,
          title: form.title,
          company_name: form.company_name,
          description: form.description,
          city: form.city || null,
        },
      });
      setForm({ source_url: "", title: "", company_name: "", city: "", description: "" });
      setImportOpen(false);
      await loadJobs();
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function prepareJob(job: Job, languages: string[]) {
    setPreparingId(job.id);
    setError(null);
    try {
      const params = new URLSearchParams();
      for (const language of languages) params.append("languages", language);
      const result = await api<PreparedJob>(`/jobs/${job.id}/prepare?${params.toString()}`, {
        method: "POST",
      });
      setPrepared((current) => ({ ...current, [job.id]: result }));
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setPreparingId(null);
    }
  }

  function confirmLanguages() {
    const job = languageJob;
    const chosen = (["fr", "es", "en"] as const).filter((code) => languageSelection[code]);
    if (!job || chosen.length === 0) return;
    setLanguageJob(null);
    void prepareJob(job, chosen);
  }

  async function prepareInterview(job: Job) {
    setInterviewBusy(job.id);
    setError(null);
    try {
      const data = await api<{ questions: Array<{ question: string; why: string; tip: string }> }>(
        `/jobs/${job.id}/interview`,
        { method: "POST" },
      );
      setInterview({ job, questions: data.questions });
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setInterviewBusy(null);
    }
  }

  async function runSearch() {
    if (searching) return;
    setSearching(true);
    setError(null);
    setSearchStatus("Recherche en cours… (collecte des sources autorisées)");
    try {
      const run = await api<AgentRun>("/runs", {
        method: "POST",
        json: { workflow: "full_search", search_config_id: configId ?? undefined },
      });
      const terminal = new Set(["succeeded", "failed", "cancelled"]);
      let current: AgentRun = run;
      const startedAt = Date.now();
      while (!terminal.has(current.status) && Date.now() - startedAt < 8 * 60 * 1000) {
        await new Promise((resolve) => setTimeout(resolve, 3000));
        current = await api<RunDetail>(`/runs/${run.id}`);
        if (!terminal.has(current.status)) {
          setSearchStatus("Recherche en cours… (analyse des offres)");
        }
      }
      if (current.status === "failed") {
        setError(current.error ?? "La recherche a échoué.");
      }
      await loadJobs();
      await loadUrls();
      await loadEttUrls();
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setSearching(false);
      setSearchStatus(null);
    }
  }

  const countryLabels = selectedCountries
    .map((code) => COUNTRY_LABELS[code] ?? code)
    .join(", ");

  return (
    <>
      <PageHeader
        title="Offres d'emploi"
        description="Résultats réels filtrés selon le périmètre pays/villes de vos critères. Sources autorisées uniquement."
        actions={
          <button
            type="button"
            onClick={() => setImportOpen((value) => !value)}
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            Importer une offre
          </button>
        }
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}

      {searchStatus ? (
        <p className="mb-4 rounded-lg border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-700">{searchStatus}</p>
      ) : null}

      <div className="mb-4 rounded-xl border border-brand-100 bg-brand-50/50 px-4 py-3 text-xs text-slate-600">
        <p className="font-semibold text-ink">Périmètre appliqué (issu des critères)</p>
        <p className="mt-1">
          Pays : <span className="font-medium">{countryLabels || "—"}</span>
          {criteria ? (
            <>
              {" "}· Score minimum : <span className="font-medium">{criteria.min_match_score}</span>
              {" "}· Français : <span className="font-medium">{criteria.french_requirement}</span>
            </>
          ) : null}
        </p>
        <p className="mt-1">
          Villes du périmètre : {selectedCities.length ? selectedCities.join(", ") : "toutes"}
        </p>
      </div>

      <div className="mb-4 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-4">
        <FormField label="Recherche par intitulé">
          <input className={inputClass} value={query} onChange={(event) => setQuery(event.target.value)} />
        </FormField>
        <div className="sm:col-span-2">
          <span className="mb-1 block text-sm font-medium text-slate-700">Villes (périmètre)</span>
          <MultiSelect
            options={cityOptions}
            value={selectedCities}
            onChange={setSelectedCities}
            placeholder="Toutes les villes du périmètre"
            addLabel="Filtrer par ville…"
          />
        </div>
        <div className="flex flex-col justify-end gap-2">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={frenchOnly} onChange={(event) => setFrenchOnly(event.target.checked)} />
            Français requis/souhaité
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={includeRemote} onChange={(event) => setIncludeRemote(event.target.checked)} />
            Inclure les offres remote
          </label>
          <button
            type="button"
            onClick={() => void runSearch()}
            disabled={searching}
            className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
            title="Relance une collecte sur les sources autorisées puis recharge les offres"
          >
            {searching ? "Recherche…" : "Actualiser (rechercher)"}
          </button>
        </div>
      </div>

      {importOpen ? (
        <form onSubmit={importJob} className="mb-4 space-y-3 rounded-xl border border-brand-100 bg-brand-50/50 p-4">
          <p className="text-sm font-semibold text-ink">Capture assistée</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField label="URL de l'annonce">
              <input required type="url" className={inputClass} value={form.source_url} onChange={(event) => setForm({ ...form, source_url: event.target.value })} />
            </FormField>
            <FormField label="Intitulé">
              <input required className={inputClass} value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} />
            </FormField>
            <FormField label="Entreprise">
              <input required className={inputClass} value={form.company_name} onChange={(event) => setForm({ ...form, company_name: event.target.value })} />
            </FormField>
            <FormField label="Ville">
              <input className={inputClass} value={form.city} onChange={(event) => setForm({ ...form, city: event.target.value })} />
            </FormField>
          </div>
          <FormField label="Description complète">
            <textarea required minLength={20} className={`${inputClass} min-h-32`} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} />
          </FormField>
          <button type="submit" disabled={busy} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
            {busy ? "Import…" : "Importer"}
          </button>
        </form>
      ) : null}

      <div className="mb-2 flex items-center justify-between text-xs text-slate-500">
        <span>
          {jobs.length} offre(s) dans ce périmètre
          {lastUpdated ? ` · actualisé à ${lastUpdated.toLocaleTimeString()}` : ""}
        </span>
        <span>{includeRemote ? "Offres remote incluses." : "Offres remote exclues."} · auto toutes les 60 s</span>
      </div>
      <p className="mb-3 text-xs text-slate-400">
        Score de compatibilité 0–100 (déterministe) avant candidature · le score ATS détaillé est calculé à la génération du CV/lettre.
      </p>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable columns={["Poste", "Score", "Entreprise", "Ville", "Publiée", "Salaire", "Source", "Action"]} empty={jobs.length === 0} emptyLabel="Aucune offre pour ce périmètre. Lancez une collecte ou élargissez les villes.">
            {rankedJobs.map((job) => (
              <tr key={job.id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <p className="font-medium text-ink">{job.title}</p>
                  {job.french_required ? <p className="text-xs text-emerald-700">Français requis</p> : job.french_desired ? <p className="text-xs text-sky-700">Français souhaité</p> : null}
                </td>
                <td className="px-4 py-3">
                  {matchScores[job.id] ? (
                    <ScoreBadge score={matchScores[job.id].score} />
                  ) : (
                    <span className="text-xs text-slate-400">—</span>
                  )}
                </td>
                <td className="px-4 py-3 text-slate-600">{job.company_name_raw}</td>
                <td className="px-4 py-3 text-slate-600">{job.city ?? "—"}</td>
                <td className="px-4 py-3 text-xs text-slate-500">{formatDate(job.published_at)}</td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {job.salary_min || job.salary_max ? `${formatMoney(job.salary_min, job.currency)} – ${formatMoney(job.salary_max, job.currency)}` : "—"}
                </td>
                <td className="px-4 py-3 text-xs uppercase text-slate-500">{job.source}</td>
                <td className="px-4 py-3">
                  <div className="flex flex-col items-end gap-1.5">
                    <a href={job.source_url} target="_blank" rel="noreferrer" className="text-xs font-semibold text-brand-600 hover:underline">
                      Ouvrir
                    </a>
                    {prepared[job.id] ? (
                      <div className="text-right">
                        <p className="text-[11px] font-semibold text-emerald-700">CV + lettre générés</p>
                        <Link href="/documents" className="text-[11px] text-brand-600 hover:underline">
                          Voir les documents
                        </Link>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setLanguageJob(job)}
                        disabled={preparingId !== null}
                        className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        title="Générer un CV adapté et une lettre de motivation"
                      >
                        {preparingId === job.id ? "Génération…" : "Valider"}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void prepareInterview(job)}
                      disabled={interviewBusy !== null}
                      className="rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
                      title="Générer des questions d'entretien pour cette offre"
                    >
                      {interviewBusy === job.id ? "Préparation…" : "Entretien"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </DataTable>
        </div>

        <aside className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="font-semibold text-ink">Agences d&apos;intérim (ETT)</h3>
            <p className="mt-1 text-xs text-slate-500">
              Sélectionnées dans vos critères. Ouvrez la page officielle, puis importez l&apos;annonce.
            </p>
            {ettUrls.length ? (
              <ul className="mt-3 space-y-2">
                {ettUrls.map((url) => (
                  <li key={url.platform}>
                    <a href={url.url} target="_blank" rel="noreferrer" className="flex items-center justify-between rounded-lg border border-emerald-100 bg-emerald-50/40 px-3 py-2 text-sm hover:bg-emerald-50">
                      <span className="font-medium text-ink">{ETT_AGENCY_LABELS[url.platform] ?? url.label}</span>
                      <span className="rounded-full bg-white px-2 py-0.5 text-[10px] uppercase text-emerald-700">ETT</span>
                    </a>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-xs text-slate-400">
                Aucune agence activée. Sélectionnez-les dans la page Critères.
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="font-semibold text-ink">Recherche assistée</h3>
            <p className="mt-1 text-xs text-slate-500">
              Ouvrez la plateforme, puis collez l&apos;annonce dans l&apos;import. Avec Adzuna configuré,
              les offres de ces plateformes (ETT incluses) arrivent automatiquement dans la liste.
            </p>
            <ul className="mt-3 space-y-2">
              {urls
                .filter((url) => url.category !== "ett")
                .slice(0, 10)
                .map((url) => (
                  <li key={url.platform}>
                    <a href={url.url} target="_blank" rel="noreferrer" className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50">
                      <span className="font-medium text-ink">{url.label}</span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] uppercase text-slate-500">{url.access}</span>
                    </a>
                  </li>
                ))}
            </ul>
          </div>
        </aside>
      </div>

      {languageJob ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 px-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h3 className="text-lg font-bold text-ink">Langues des documents</h3>
            <p className="mt-1 text-sm text-slate-500">
              {languageJob.title} — {languageJob.company_name_raw}
            </p>
            <p className="mt-2 text-xs text-slate-400">
              Un CV et une lettre seront générés en DOCX et PDF pour chaque langue cochée.
            </p>
            <div className="mt-4 space-y-2">
              {([
                ["fr", "Français (FR)"],
                ["es", "Espagnol (ES)"],
                ["en", "Anglais (ENG)"],
              ] as const).map(([code, label]) => (
                <label key={code} className="flex cursor-pointer items-center gap-3 rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50">
                  <input
                    type="checkbox"
                    checked={languageSelection[code]}
                    onChange={(event) =>
                      setLanguageSelection((current) => ({ ...current, [code]: event.target.checked }))
                    }
                  />
                  {label}
                </label>
              ))}
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setLanguageJob(null)}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
              >
                Annuler
              </button>
              <button
                type="button"
                onClick={confirmLanguages}
                disabled={!languageSelection.fr && !languageSelection.es && !languageSelection.en}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                Générer
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {interview ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 px-4">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-lg font-bold text-ink">Préparation d&apos;entretien</h3>
                <p className="mt-1 text-sm text-slate-500">
                  {interview.job.title} — {interview.job.company_name_raw}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setInterview(null)}
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                Fermer
              </button>
            </div>
            <ol className="mt-4 space-y-3">
              {interview.questions.map((item, index) => (
                <li key={index} className="rounded-lg border border-slate-200 p-3">
                  <p className="text-sm font-semibold text-ink">
                    {index + 1}. {item.question}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">Pourquoi : {item.why}</p>
                  <p className="mt-1 text-xs text-emerald-700">Conseil : {item.tip}</p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      ) : null}
    </>
  );
}