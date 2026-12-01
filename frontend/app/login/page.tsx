"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { getToken, login, register } from "@/lib/api";
import { inputClass } from "@/components/FormField";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (getToken()) router.replace("/");
  }, [router]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "register") {
        await register(email, password, fullName);
      }
      await login(email, password);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Connexion impossible.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-100 via-white to-brand-50 px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-7 shadow-lg">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-600">Jobhunter</p>
        <h1 className="mt-2 text-2xl font-bold text-ink">AI Spain</h1>
        <p className="mt-1 text-sm text-slate-500">
          Finance &amp; comptabilité en Espagne — validation humaine obligatoire.
        </p>

        <div className="mt-5 grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-1 text-sm">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`rounded-md px-3 py-1.5 font-medium ${mode === "login" ? "bg-white shadow-sm" : "text-slate-500"}`}
          >
            Connexion
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`rounded-md px-3 py-1.5 font-medium ${mode === "register" ? "bg-white shadow-sm" : "text-slate-500"}`}
          >
            Créer un compte
          </button>
        </div>

        <form onSubmit={submit} className="mt-5 space-y-4">
          {mode === "register" ? (
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-slate-700">Nom complet</span>
              <input
                className={inputClass}
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                placeholder="Camille Dupont"
              />
            </label>
          ) : null}

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-slate-700">E-mail</span>
            <input
              type="email"
              required
              className={inputClass}
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="vous@exemple.es"
            />
          </label>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-slate-700">Mot de passe</span>
            <input
              type="password"
              required
              minLength={mode === "register" ? 10 : 1}
              className={inputClass}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="10 caractères minimum"
            />
          </label>

          {error ? (
            <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {error}
            </p>
          ) : null}

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
          >
            {busy ? "Traitement…" : mode === "login" ? "Se connecter" : "Créer et se connecter"}
          </button>
        </form>

        <p className="mt-5 text-center text-[11px] leading-relaxed text-slate-400">
          Aucune candidature n&apos;est envoyée automatiquement. Vos documents restent privés.
        </p>
      </div>
    </div>
  );
}