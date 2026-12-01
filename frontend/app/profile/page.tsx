"use client";

import { useEffect, useState } from "react";

import { FormField, inputClass } from "@/components/FormField";
import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { Profile } from "@/lib/types";

const SKILL_LABELS: Record<string, string> = {
  accounting: "Comptabilité",
  finance: "Finance",
  audit_tax: "Audit & fiscalité",
  reporting: "Reporting",
  other: "Autres",
};

const LEVEL_LABELS: Record<string, string> = {
  basic: "notions",
  intermediate: "intermédiaire",
  advanced: "avancé",
  expert: "expert",
};

function asRecords(value: unknown): Array<Record<string, unknown>> {
  return Array.isArray(value) ? (value as Array<Record<string, unknown>>) : [];
}

function asStrings(value: unknown): string[] {
  return Array.isArray(value) ? value.map((item) => String(item)).filter(Boolean) : [];
}

function text(record: Record<string, unknown>, key: string): string {
  const value = record[key];
  return value === null || value === undefined || value === "" ? "—" : String(value);
}

export default function ProfilePage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [headline, setHeadline] = useState("");
  const [summary, setSummary] = useState("");
  const [years, setYears] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const data = await api<Profile>("/profile");
      setProfile(data);
      setHeadline(data.headline ?? "");
      setSummary(data.summary ?? "");
      setYears(data.years_experience === null ? "" : String(data.years_experience));
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await api<Profile>("/profile", {
        method: "PATCH",
        json: {
          headline,
          summary,
          years_experience: years === "" ? null : Number(years),
        },
      });
      setProfile(updated);
      setMessage("Profil enregistré. Pensez à le valider.");
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function validate() {
    setBusy(true);
    try {
      const updated = await api<Profile>("/profile/validate", { method: "POST" });
      setProfile(updated);
      setMessage("Profil validé par vous. Il servira au matching.");
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function reanalyze() {
    if (!profile) return;
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      await api(`/cv/analyze/${profile.id}`, { method: "POST" });
      await load();
      setMessage("CV réanalysé. Vérifiez les expériences et formations extraites.");
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  const experiences = asRecords(profile?.experiences);
  const education = asRecords(profile?.education);
  const software = asRecords(profile?.software);
  const languages = asRecords(profile?.languages);
  const skills = (profile?.skills ?? {}) as Record<string, string[]>;

  return (
    <>
      <PageHeader
        title="Profil professionnel"
        description="Vérifiez et corrigez les informations extraites. La validation humaine est requise avant utilisation."
        actions={
          profile ? (
            <div className="flex flex-wrap gap-2">
              {profile.original_cv_filename ? (
                <button
                  type="button"
                  onClick={reanalyze}
                  disabled={busy}
                  className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
                >
                  Réanalyser le CV
                </button>
              ) : null}
              <button
                type="button"
                onClick={validate}
                disabled={busy || profile.validated_by_user}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {profile.validated_by_user ? "Déjà validé" : "Valider le profil"}
              </button>
            </div>
          ) : null
        }
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </p>
      ) : null}
      {message ? (
        <p className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {message}
        </p>
      ) : null}

      {profile ? (
        <div className="grid gap-5 lg:grid-cols-3">
          <form onSubmit={save} className="space-y-4 self-start rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-ink">Synthèse</h3>
              <span className="text-xs text-slate-500">v{profile.version}</span>
            </div>
            <FormField label="Nom (extrait du CV)">
              <input className={`${inputClass} bg-slate-50 text-slate-600`} value={profile.full_name ?? "—"} readOnly />
            </FormField>
            <FormField label="Titre professionnel">
              <input className={inputClass} value={headline} onChange={(event) => setHeadline(event.target.value)} />
            </FormField>
            <FormField label="Résumé">
              <textarea className={`${inputClass} min-h-28`} value={summary} onChange={(event) => setSummary(event.target.value)} />
            </FormField>
            <FormField label="Années d'expérience" hint="Ne surestimez pas : le matching s'appuie sur ce chiffre.">
              <input type="number" step="0.5" min="0" className={inputClass} value={years} onChange={(event) => setYears(event.target.value)} />
            </FormField>
            <button type="submit" disabled={busy} className="w-full rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
              Enregistrer
            </button>
            <p className="text-xs text-slate-400">CV original : {profile.original_cv_filename ?? "—"}</p>
          </form>

          <section className="space-y-4 lg:col-span-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="font-semibold text-ink">Expériences</h3>
                <span className="text-xs text-slate-500">{experiences.length}</span>
              </div>
              {experiences.length ? (
                <ol className="space-y-4">
                  {experiences.map((experience, index) => {
                    const missions = [...asStrings(experience.missions), ...asStrings(experience.achievements)];
                    return (
                      <li key={index} className="relative border-l-2 border-brand-100 pl-4">
                        <span className="absolute -left-[5px] top-1.5 h-2 w-2 rounded-full bg-brand-500" />
                        <p className="text-sm font-semibold text-ink">{text(experience, "title")}</p>
                        <p className="text-xs text-slate-600">
                          {text(experience, "company")}
                          {experience.city ? ` · ${String(experience.city)}` : ""}
                          {experience.sector ? ` · ${String(experience.sector)}` : ""}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {text(experience, "start")} → {experience.is_current ? "aujourd'hui" : text(experience, "end")}
                        </p>
                        {missions.length ? (
                          <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs text-slate-600">
                            {missions.slice(0, 6).map((mission, missionIndex) => (
                              <li key={missionIndex}>{mission}</li>
                            ))}
                          </ul>
                        ) : null}
                      </li>
                    );
                  })}
                </ol>
              ) : (
                <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  Aucune expérience extraite automatiquement. Le format du CV est peut-être
                  inhabituel : ouvre chaque poste sur une ligne puis les dates, ou active
                  <span className="font-semibold"> LLM_MODE=live</span> pour une extraction plus fine.
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="font-semibold text-ink">Formations</h3>
                <span className="text-xs text-slate-500">{education.length}</span>
              </div>
              {education.length ? (
                <ul className="space-y-3">
                  {education.map((item, index) => (
                    <li key={index} className="flex items-start justify-between gap-3 border-b border-slate-100 pb-3 last:border-0 last:pb-0">
                      <div>
                        <p className="text-sm font-medium text-ink">{text(item, "degree")}</p>
                        <p className="text-xs text-slate-500">{text(item, "institution")}</p>
                      </div>
                      <span className="whitespace-nowrap rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600">
                        {item.year ? String(item.year) : "—"}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400">Aucune formation extraite.</p>
              )}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="mb-3 font-semibold text-ink">Compétences</h3>
                {Object.entries(skills).some(([, values]) => values?.length) ? (
                  <div className="space-y-3">
                    {Object.entries(skills).map(([group, values]) =>
                      values?.length ? (
                        <div key={group}>
                          <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                            {SKILL_LABELS[group] ?? group}
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {values.map((value) => (
                              <span key={value} className="rounded-full border border-brand-100 bg-brand-50 px-2 py-0.5 text-[11px] text-brand-700">
                                {value}
                              </span>
                            ))}
                          </div>
                        </div>
                      ) : null,
                    )}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">Aucune compétence détectée.</p>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="mb-3 font-semibold text-ink">Logiciels</h3>
                {software.length ? (
                  <div className="flex flex-wrap gap-1.5">
                    {software.map((item, index) => (
                      <span key={index} className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700">
                        {text(item, "name")}
                        <span className="ml-1 text-slate-400">{LEVEL_LABELS[String(item.level)] ?? String(item.level ?? "")}</span>
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">Aucun logiciel détecté.</p>
                )}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="mb-3 font-semibold text-ink">Langues</h3>
                {languages.length ? (
                  <div className="flex flex-wrap gap-1.5">
                    {languages.map((item, index) => (
                      <span key={index} className="rounded-full border border-emerald-100 bg-emerald-50 px-2 py-0.5 text-[11px] text-emerald-700">
                        {String(item.language ?? "").toUpperCase()} · {String(item.level ?? "")}
                        {item.level_source === "inferred" ? <span className="ml-1 text-emerald-600/70">(déduit)</span> : null}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">Aucune langue détectée.</p>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="mb-3 font-semibold text-ink">Analyse</h3>
                <p className="text-[10px] font-semibold uppercase tracking-wide text-emerald-700">Forces</p>
                <ul className="mb-3 mt-1 list-disc space-y-0.5 pl-4 text-xs text-slate-600">
                  {asStrings(profile.strengths).length ? (
                    asStrings(profile.strengths).slice(0, 5).map((item) => <li key={item}>{item}</li>)
                  ) : (
                    <li>—</li>
                  )}
                </ul>
                <p className="text-[10px] font-semibold uppercase tracking-wide text-amber-700">À combler</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-slate-600">
                  {asStrings(profile.gaps).length ? (
                    asStrings(profile.gaps).slice(0, 5).map((item) => <li key={item}>{item}</li>)
                  ) : (
                    <li>—</li>
                  )}
                </ul>
                {asStrings(profile.suggested_titles).length ? (
                  <div className="mt-3">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">Intitulés suggérés</p>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {asStrings(profile.suggested_titles).slice(0, 6).map((item) => (
                        <span key={item} className="rounded-full border border-slate-200 px-2 py-0.5 text-[11px] text-slate-600">
                          {item}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            </div>

            <p className="text-xs text-slate-400">
              Dernière activité : {formatDate(profile.validated_by_user ? new Date().toISOString() : null)}
            </p>
          </section>
        </div>
      ) : (
        <p className="text-sm text-slate-500">{error ? "Importez d'abord un CV." : "Chargement du profil…"}</p>
      )}
    </>
  );
}