"use client";

import { useCallback, useEffect, useState } from "react";

import { DataTable } from "@/components/DataTable";
import { FormField, inputClass } from "@/components/FormField";
import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";
import { formatDateTime, statusLabel } from "@/lib/format";
import type { Application, DocumentRecord, Job } from "@/lib/types";

export default function ApplicationsPage() {
  const [applications, setApplications] = useState<Application[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [jobId, setJobId] = useState("");
  const [cvId, setCvId] = useState("");
  const [letterId, setLetterId] = useState("");
  const [notes, setNotes] = useState("");
  const [draft, setDraft] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [apps, jobList, docs] = await Promise.all([
        api<Application[]>("/applications?limit=200"),
        api<Job[]>("/jobs?limit=200"),
        api<DocumentRecord[]>("/documents?limit=200"),
      ]);
      setApplications(apps);
      setJobs(jobList);
      setDocuments(docs);
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await api<Application>("/applications", {
        method: "POST",
        json: {
          job_id: jobId,
          cv_document_id: cvId || null,
          letter_document_id: letterId || null,
          notes: notes || null,
        },
      });
      setJobId("");
      setCvId("");
      setLetterId("");
      setNotes("");
      setMessage("Candidature créée en brouillon. Elle doit être approuvée puis marquée envoyée par vous.");
      await load();
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function act(application: Application, action: "approve" | "mark-sent" | "follow-up") {
    setBusy(true);
    setError(null);
    try {
      if (action === "follow-up") {
        const response = await api<Record<string, unknown>>(`/applications/${application.id}/follow-up`, { method: "POST" });
        setDraft(response);
      } else {
        await api<Application>(`/applications/${application.id}/${action}`, { method: "POST" });
        setMessage(action === "approve" ? "Candidature approuvée." : "Envoi enregistré.");
      }
      await load();
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function addEvent(application: Application, eventType: string) {
    setBusy(true);
    try {
      await api(`/applications/${application.id}/events`, {
        method: "POST",
        json: { event_type: eventType, payload: {} },
      });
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
        title="Candidatures"
        description="Aucun envoi automatique. Vous approuvez, vous envoyez, puis vous enregistrez l'envoi et les réponses."
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}
      {message ? (
        <p className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{message}</p>
      ) : null}

      <form onSubmit={create} className="mb-5 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-4">
        <FormField label="Offre">
          <select required className={inputClass} value={jobId} onChange={(event) => setJobId(event.target.value)}>
            <option value="">Sélectionner…</option>
            {jobs.map((job) => (
              <option key={job.id} value={job.id}>
                {job.title} — {job.company_name_raw}
              </option>
            ))}
          </select>
        </FormField>
        <FormField label="CV">
          <select className={inputClass} value={cvId} onChange={(event) => setCvId(event.target.value)}>
            <option value="">—</option>
            {documents.filter((document) => document.kind === "cv" && !document.is_original).map((document) => (
              <option key={document.id} value={document.id}>
                CV {document.language.toUpperCase()} v{document.version}
              </option>
            ))}
          </select>
        </FormField>
        <FormField label="Lettre">
          <select className={inputClass} value={letterId} onChange={(event) => setLetterId(event.target.value)}>
            <option value="">—</option>
            {documents.filter((document) => document.kind === "cover_letter").map((document) => (
              <option key={document.id} value={document.id}>
                Lettre {document.language.toUpperCase()} v{document.version}
              </option>
            ))}
          </select>
        </FormField>
        <div className="flex items-end gap-2">
          <input className={inputClass} placeholder="Note" value={notes} onChange={(event) => setNotes(event.target.value)} />
          <button type="submit" disabled={busy || !jobId} className="whitespace-nowrap rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
            Créer
          </button>
        </div>
      </form>

      <DataTable columns={["Offre", "Statut", "Approuvée", "Envoyée le", "Réponse", "Actions"]} empty={applications.length === 0}>
        {applications.map((application) => {
          const job = jobs.find((item) => item.id === application.job_id);
          return (
            <tr key={application.id} className="align-top hover:bg-slate-50">
              <td className="px-4 py-3">
                <p className="font-medium text-ink">{job?.title ?? application.job_id.slice(0, 8)}</p>
                <p className="text-xs text-slate-500">{job?.company_name_raw ?? "—"}</p>
              </td>
              <td className="px-4 py-3">
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs">{statusLabel(application.status)}</span>
              </td>
              <td className="px-4 py-3 text-xs">{application.approved_by_user ? "Oui" : "Non"}</td>
              <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(application.applied_at)}</td>
              <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(application.responded_at)}</td>
              <td className="px-4 py-3">
                <div className="flex flex-wrap gap-2 text-xs">
                  {!application.approved_by_user ? (
                    <button type="button" onClick={() => void act(application, "approve")} disabled={busy} className="rounded border border-emerald-200 bg-emerald-50 px-2 py-1 font-semibold text-emerald-700 disabled:opacity-50">
                      Approuver
                    </button>
                  ) : null}
                  {application.approved_by_user && application.status === "ready" ? (
                    <button type="button" onClick={() => void act(application, "mark-sent")} disabled={busy} className="rounded border border-brand-200 bg-brand-50 px-2 py-1 font-semibold text-brand-700 disabled:opacity-50">
                      Marquer envoyée
                    </button>
                  ) : null}
                  {application.applied_at ? (
                    <button type="button" onClick={() => void act(application, "follow-up")} disabled={busy} className="rounded border border-slate-200 px-2 py-1 text-slate-600 disabled:opacity-50">
                      Relance
                    </button>
                  ) : null}
                  <button type="button" onClick={() => void addEvent(application, "interview")} disabled={busy} className="rounded border border-slate-200 px-2 py-1 text-slate-600 disabled:opacity-50">
                    Entretien
                  </button>
                  <button type="button" onClick={() => void addEvent(application, "rejected")} disabled={busy} className="rounded border border-slate-200 px-2 py-1 text-slate-600 disabled:opacity-50">
                    Refus
                  </button>
                </div>
              </td>
            </tr>
          );
        })}
      </DataTable>

      {draft ? (
        <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-ink">Brouillon de relance (non envoyé)</h3>
            <button type="button" onClick={() => setDraft(null)} className="text-xs text-slate-500 hover:underline">
              Fermer
            </button>
          </div>
          <pre className="mt-3 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
            {JSON.stringify(draft, null, 2)}
          </pre>
        </section>
      ) : null}
    </>
  );
}