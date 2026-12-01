"use client";

import { useEffect, useState } from "react";

import { DataTable } from "@/components/DataTable";
import { PageHeader } from "@/components/PageHeader";
import { ScoreBadge } from "@/components/ScoreBadge";
import { api, downloadDocument, type ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { DocumentRecord } from "@/lib/types";

interface AtsEvaluation {
  cycle: number;
  score: number;
  breakdown: Record<string, number>;
  issues: Array<{ issue?: string; severity?: string }>;
  missing_keywords: string[];
  created_at: string;
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [kind, setKind] = useState("");
  const [selected, setSelected] = useState<DocumentRecord | null>(null);
  const [ats, setAts] = useState<AtsEvaluation[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const params = new URLSearchParams({ limit: "200" });
      if (kind) params.set("kind", kind);
      setDocuments(await api<DocumentRecord[]>(`/documents?${params.toString()}`));
      setError(null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  useEffect(() => {
    void load();
  }, [kind]);

  async function open(document: DocumentRecord) {
    setSelected(document);
    if (document.kind !== "cv") {
      setAts([]);
      return;
    }
    try {
      setAts(await api<AtsEvaluation[]>(`/documents/${document.id}/ats`));
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  async function reevaluate() {
    if (!selected) return;
    setBusy(true);
    try {
      await api(`/documents/${selected.id}/ats`, { method: "POST" });
      setAts(await api<AtsEvaluation[]>(`/documents/${selected.id}/ats`));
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
        title="Documents"
        description="CV optimisés et lettres de motivation. Le score ATS affiché est une estimation interne, jamais une garantie."
      />

      {error ? (
        <p className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>
      ) : null}

      <div className="mb-4 flex gap-2 text-sm">
        {[
          ["", "Tous"],
          ["cv", "CV"],
          ["cover_letter", "Lettres"],
        ].map(([value, label]) => (
          <button
            key={value}
            type="button"
            onClick={() => setKind(value)}
            className={`rounded-lg border px-3 py-1.5 ${
              kind === value ? "border-brand-200 bg-brand-50 font-semibold text-brand-700" : "border-slate-200 bg-white text-slate-600"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable columns={["Type", "Langue", "Format", "Version", "Score ATS", "Créé le", ""]} empty={documents.length === 0}>
            {documents.map((document) => (
              <tr key={document.id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <p className="font-medium text-ink">{document.kind === "cv" ? "CV" : "Lettre"}</p>
                  {document.is_original ? <p className="text-xs text-slate-400">Original importé</p> : null}
                </td>
                <td className="px-4 py-3 uppercase text-slate-600">{document.language}</td>
                <td className="px-4 py-3 text-xs font-semibold text-slate-600">{document.format.toUpperCase()}</td>
                <td className="px-4 py-3 text-slate-600">v{document.version}</td>
                <td className="px-4 py-3">
                  {document.ats_score !== null ? <ScoreBadge score={document.ats_score} /> : <span className="text-xs text-slate-400">—</span>}
                </td>
                <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(document.created_at)}</td>
                <td className="px-4 py-3 text-right">
                  <div className="flex justify-end gap-2 text-xs">
                    {!document.is_original ? (
                      <button
                        type="button"
                        onClick={() => void downloadDocument(document.id, `${document.kind}-${document.language}-v${document.version}.${document.format}`)}
                        className="font-semibold text-brand-600 hover:underline"
                      >
                        Télécharger
                      </button>
                    ) : null}
                    <button type="button" onClick={() => open(document)} className="text-slate-600 hover:underline">
                      Détail
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </DataTable>
        </div>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Évaluation ATS</h3>
          {selected ? (
            <div className="mt-3 space-y-3">
              <p className="text-sm text-slate-600">
                {selected.kind === "cv" ? "CV" : "Lettre"} {selected.language.toUpperCase()} · v{selected.version}
              </p>
              {selected.kind === "cv" ? (
                <>
                  <button type="button" onClick={reevaluate} disabled={busy} className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
                    {busy ? "Évaluation…" : "Relancer l'évaluation"}
                  </button>
                  {ats.length ? (
                    <ul className="space-y-3">
                      {ats.map((evaluation) => (
                        <li key={evaluation.cycle} className="rounded-lg border border-slate-200 p-3">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-semibold text-slate-500">Cycle {evaluation.cycle}</span>
                            <ScoreBadge score={evaluation.score} />
                          </div>
                          {evaluation.missing_keywords.length ? (
                            <p className="mt-2 text-xs text-amber-700">
                              Mots-clés absents : {evaluation.missing_keywords.slice(0, 6).join(", ")}
                            </p>
                          ) : null}
                          {evaluation.issues.length ? (
                            <ul className="mt-2 list-disc pl-4 text-xs text-slate-600">
                              {evaluation.issues.slice(0, 4).map((issue, index) => (
                                <li key={index}>{issue.issue ?? JSON.stringify(issue)}</li>
                              ))}
                            </ul>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-slate-400">Aucune évaluation enregistrée.</p>
                  )}
                </>
              ) : (
                <p className="text-xs text-slate-400">L&apos;ATS ne s&apos;applique qu&apos;aux CV.</p>
              )}
            </div>
          ) : (
            <p className="mt-3 text-sm text-slate-400">Sélectionnez un document.</p>
          )}
        </aside>
      </div>
    </>
  );
}