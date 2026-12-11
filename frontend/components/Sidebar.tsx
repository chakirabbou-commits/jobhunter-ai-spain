"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Tableau de bord", icon: "◉" },
  { href: "/profile", label: "Profil", icon: "◌" },
  { href: "/cv", label: "Import CV", icon: "▤" },
  { href: "/criteria", label: "Critères", icon: "≡" },
  { href: "/companies", label: "Entreprises", icon: "▣" },
  { href: "/jobs", label: "Offres", icon: "▦" },
  { href: "/matches", label: "Matching", icon: "◈" },
  { href: "/insights", label: "Compétences", icon: "◆" },
  { href: "/documents", label: "Documents", icon: "▧" },
  { href: "/applications", label: "Candidatures", icon: "✓" },
  { href: "/history", label: "Historique", icon: "↻" },
  { href: "/agents", label: "Agents", icon: "⚙" },
  { href: "/settings", label: "Réglages", icon: "⌘" },
  { href: "/reports", label: "Rapports", icon: "▥" },
];

export function Sidebar({ email }: { email?: string }) {
  const pathname = usePathname() ?? "";

  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
      <div className="border-b border-slate-200 px-5 py-5">
        <p className="text-xs font-semibold uppercase tracking-widest text-brand-600">Jobhunter</p>
        <h1 className="mt-1 text-lg font-bold text-ink">AI Spain</h1>
        <p className="mt-1 text-xs text-slate-500">Finance &amp; comptabilité</p>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
                active
                  ? "bg-brand-50 font-semibold text-brand-700"
                  : "text-slate-600 hover:bg-slate-50 hover:text-ink"
              }`}
            >
              <span className="w-4 text-center text-xs opacity-70">{item.icon}</span>
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-slate-200 px-5 py-4">
        <p className="truncate text-xs text-slate-500" title={email}>
          {email ?? "—"}
        </p>
        <p className="mt-1 text-[11px] text-slate-400">Validation humaine obligatoire</p>
      </div>
    </aside>
  );
}