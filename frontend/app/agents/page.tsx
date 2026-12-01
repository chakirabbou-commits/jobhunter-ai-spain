"use client";

import { AgentCard } from "@/components/AgentCard";
import { PageHeader } from "@/components/PageHeader";

const AGENTS = [
  {
    name: "CV Analyst",
    role: "Agent 1",
    deterministic: false,
    description: "Extrait un profil structuré fidèle au CV : expériences, formations, compétences, logiciels et langues. Aucune invention.",
  },
  {
    name: "Profile Manager",
    role: "Agent 2",
    deterministic: true,
    description: "Normalise les critères de recherche, versionne chaque changement et vérifie la cohérence des seuils.",
  },
  {
    name: "Company Hunter",
    role: "Agent 3",
    deterministic: false,
    description: "Identifie les entreprises espagnoles liées au marché francophone. Sans preuve sourcée, le statut reste « unverified ».",
  },
  {
    name: "Job Hunter",
    role: "Agent 4",
    deterministic: true,
    description: "Filtre et normalise les offres issues des sources autorisées, puis déduplique par contenu et clé métier.",
  },
  {
    name: "Job Matcher",
    role: "Agent 5",
    deterministic: false,
    description: "Calcule un score pondéré en code (6 dimensions) et demande au LLM uniquement une justification textuelle.",
  },
  {
    name: "CV Optimizer",
    role: "Agent 6",
    deterministic: false,
    description: "Adapte le CV à l'offre sans ajouter de faits absents. Un filtre déterministe retire tout élément inventé.",
  },
  {
    name: "ATS Evaluator",
    role: "Agent 7",
    deterministic: false,
    description: "Évalue la lisibilité ATS sur 100. Score interne estimé, boucle d'amélioration limitée à 3 cycles.",
  },
  {
    name: "Cover Letter",
    role: "Agent 8",
    deterministic: false,
    description: "Rédige une lettre en français ou en espagnol, ancrée dans le profil et l'offre, sans flatterie inventée.",
  },
  {
    name: "Quality Controller",
    role: "Agent 9",
    deterministic: false,
    description: "Contrôle la fidélité, la cohérence et les affirmations non prouvées. Les problèmes bloquants empêchent la validation.",
  },
  {
    name: "Application Manager",
    role: "Agent 10",
    deterministic: true,
    description: "Suit les candidatures, prépare les relances et calcule les statistiques. Ne possède aucune capacité d'envoi.",
  },
];

export default function AgentsPage() {
  return (
    <>
      <PageHeader
        title="Les 10 agents"
        description="Chaque agent a une responsabilité unique. Les agents ne s'appellent jamais entre eux : LangGraph orchestre l'état partagé."
      />

      <div className="mb-5 rounded-xl border border-brand-100 bg-brand-50/60 p-4 text-sm text-slate-700">
        <p className="font-semibold text-ink">Principe de séparation</p>
        <p className="mt-1 leading-relaxed">
          Le LLM propose, le code vérifie, l&apos;humain valide. Le scoring, la déduplication, la détection
          d&apos;inventions et le calcul ATS sont déterministes. Le LLM ne décide jamais seul d&apos;un fait.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {AGENTS.map((agent) => (
          <AgentCard key={agent.name} {...agent} />
        ))}
      </div>

      <section className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="font-semibold text-ink">Workflow</h3>
        <p className="mt-2 font-mono text-xs leading-relaxed text-slate-600">
          company_hunter → job_hunter → job_matcher → select → cv_optimizer → ats_evaluator
          → (boucle max 3) → cover_letter → quality_controller → (reprise max 1) → finalize
        </p>
      </section>
    </>
  );
}