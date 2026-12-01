export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" }).format(date);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat("fr-FR", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatMoney(value: number | null | undefined, currency = "EUR"): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(value);
}

export function scoreTone(score: number): string {
  if (score >= 85) return "bg-emerald-100 text-emerald-800 border-emerald-200";
  if (score >= 72) return "bg-sky-100 text-sky-800 border-sky-200";
  if (score >= 60) return "bg-amber-100 text-amber-800 border-amber-200";
  return "bg-rose-100 text-rose-800 border-rose-200";
}

export function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    draft: "Brouillon",
    ready: "Prête",
    sent: "Envoyée",
    acknowledged: "Accusé reçu",
    interview: "Entretien",
    offer: "Offre",
    rejected: "Refus",
    withdrawn: "Retirée",
    no_response: "Sans réponse",
    discovered: "Découverte",
    verified: "Vérifiée",
    expired: "Expirée",
    duplicate: "Doublon",
    matched: "Matchée",
    shortlisted: "Présélectionnée",
    archived: "Archivée",
    pending: "En attente",
    running: "En cours",
    succeeded: "Réussi",
    failed: "Échoué",
    cancelled: "Annulé",
    budget_exceeded: "Budget dépassé",
  };
  return labels[status] ?? status;
}

export function percent(value: number, digits = 0): string {
  return `${(value * 100).toFixed(digits)} %`;
}