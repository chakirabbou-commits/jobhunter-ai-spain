"use client";

import Link from "next/link";
import { useState } from "react";

import { FileDropzone } from "@/components/FileDropzone";
import { PageHeader } from "@/components/PageHeader";
import { api, type ApiError } from "@/lib/api";

interface CvUploadResponse {
  profile_id: string;
  run_id: string | null;
  structured: Record<string, unknown>;
  warnings: string[];
  tokens_in: number;
  tokens_out: number;
}

export default function CvPage() {
  const [result, setResult] = useState<CvUploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function upload(file: File) {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await api<CvUploadResponse>("/cv/upload", { method: "POST", body: form });
      setResult(response);
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Import du CV"
        description="Le fichier original est conservé. L'analyse produit un profil structuré que vous validez ensuite."
      />

      <div className="grid gap-5 lg:grid-cols-2">
        <div>
          <FileDropzone onFile={upload} disabled={busy} />
          {busy ? <p className="mt-3 text-sm text-slate-500">Analyse en cours…</p> : null}
          {error ? (
            <p className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </p>
          ) : null}

          <div className="mt-4 rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-600">
            <p className="font-medium text-ink">Règles de fidélité</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-relaxed">
              <li>Aucun diplôme, poste ou logiciel n&apos;est inventé.</li>
              <li>Les niveaux de langue non mentionnés sont marqués comme inférés.</li>
              <li>Vous pouvez corriger chaque champ avant validation.</li>
            </ul>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-ink">Résultat de l&apos;analyse</h3>
          {result ? (
            <div className="mt-3 space-y-3">
              <p className="text-xs text-slate-500">
                Profil <span className="font-mono">{result.profile_id.slice(0, 8)}</span>
                {result.run_id ? ` · run ${result.run_id.slice(0, 8)}` : ""} ·{" "}
                {result.tokens_in + result.tokens_out} tokens
              </p>

              {result.warnings.length ? (
                <ul className="space-y-1 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  {result.warnings.map((warning) => (
                    <li key={warning}>⚠ {warning}</li>
                  ))}
                </ul>
              ) : null}

              <div className="flex gap-2">
                <Link
                  href="/profile"
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  Vérifier le profil
                </Link>
                <Link
                  href="/history"
                  className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
                >
                  Voir le run
                </Link>
              </div>

              <pre className="max-h-80 overflow-auto rounded-lg bg-slate-900 p-3 text-xs leading-relaxed text-slate-100">
                {JSON.stringify(result.structured, null, 2)}
              </pre>
            </div>
          ) : (
            <p className="mt-3 text-sm text-slate-400">
              Déposez un CV PDF ou DOCX pour afficher le profil structuré.
            </p>
          )}
        </div>
      </div>
    </>
  );
}