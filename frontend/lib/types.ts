export type UUID = string;

export interface User {
  id: UUID;
  email: string;
  full_name: string | null;
  locale: string;
  is_admin: boolean;
  created_at: string;
}

export interface LanguageRequirement {
  language: string;
  min_level: string;
  required: boolean;
}

export interface SearchCriteria {
  countries: string[];
  cities: string[];
  sectors: string[];
  job_titles: string[];
  salary_min: number | null;
  salary_max: number | null;
  currency: string;
  experience_min_years: number;
  experience_max_years: number;
  languages: LanguageRequirement[];
  remote_types: string[];
  contract_types: string[];
  company_sizes: string[];
  require_french_market_link: boolean;
  french_requirement: "required" | "desired" | "any";
  spanish_level_min: string;
  software: string[];
  published_within_days: number;
  min_match_score: number;
  max_jobs_per_run: number;
  exclude_companies: string[];
  sources: Array<{ kind: string; identifier: string; company_name?: string | null }>;
  agencies: string[];
  notes: string;
}

export interface SearchConfig {
  id: UUID;
  name: string;
  description: string | null;
  is_active: boolean;
  current_version: number;
  created_at: string;
  updated_at: string;
}

export interface SearchConfigDetail extends SearchConfig {
  criteria: SearchCriteria;
}

export interface CriteriaVersion {
  id: UUID;
  version: number;
  criteria: Record<string, unknown>;
  change_reason: string | null;
  created_at: string;
}

export interface Profile {
  id: UUID;
  full_name?: string | null;
  version: number;
  headline: string | null;
  summary: string | null;
  years_experience: number | null;
  experiences: Array<Record<string, unknown>>;
  education: Array<Record<string, unknown>>;
  skills: Record<string, string[]>;
  software: Array<Record<string, unknown>>;
  languages: Array<Record<string, unknown>>;
  certifications: Array<Record<string, unknown>>;
  strengths: Array<Record<string, unknown>>;
  gaps: Array<Record<string, unknown>>;
  suggested_titles: Array<Record<string, unknown>>;
  contact: Record<string, unknown>;
  validated_by_user: boolean;
  original_cv_filename: string | null;
}

export interface Company {
  id: UUID;
  name: string;
  city: string | null;
  country: string;
  website: string | null;
  careers_url: string | null;
  sector: string | null;
  size_estimate: string | null;
  french_market_link: string | null;
  french_speaking_flag: boolean;
  confidence: number;
  status: string;
  last_verified_at: string | null;
  evidence?: Evidence[];
}

export interface Evidence {
  id: UUID;
  claim_type: string;
  quote: string;
  source_url: string | null;
  verified_at: string | null;
  created_at: string;
}

export interface Job {
  id: UUID;
  title: string;
  company_name_raw: string;
  city: string | null;
  country: string;
  source: string;
  source_url: string;
  published_at: string | null;
  salary_min: number | null;
  salary_max: number | null;
  currency: string;
  contract_type: string | null;
  remote_type: string | null;
  seniority: string | null;
  french_required: boolean;
  french_desired: boolean;
  status: string;
  last_verified_at: string | null;
  description?: string;
  skills?: string[];
  software?: string[];
  languages?: Array<Record<string, unknown>>;
  experience_years_min?: number | null;
  sector?: string | null;
}

export interface Match {
  id: UUID;
  job_id: UUID;
  score: number;
  subscores: Record<string, number>;
  weights_snapshot: Record<string, number>;
  matched_skills: string[];
  missing_skills: string[];
  strengths: string[];
  weaknesses: string[];
  rationale: string | null;
  recommendation: string | null;
  created_at: string;
}

export interface MatchWithJob {
  match: Match;
  job: Job;
}

export interface DocumentRecord {
  id: UUID;
  job_id: UUID | null;
  kind: "cv" | "cover_letter";
  language: string;
  version: number;
  is_original: boolean;
  format: string;
  ats_score: number | null;
  created_at: string;
  content?: Record<string, unknown>;
}

export interface Application {
  id: UUID;
  job_id: UUID;
  match_id: UUID | null;
  cv_document_id: UUID | null;
  letter_document_id: UUID | null;
  status: string;
  approved_by_user: boolean;
  applied_at: string | null;
  responded_at: string | null;
  follow_up_at: string | null;
  notes: string | null;
  created_at: string;
  events?: ApplicationEvent[];
}

export interface ApplicationEvent {
  id: UUID;
  event_type: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface AgentRun {
  id: UUID;
  workflow: string;
  status: string;
  error: string | null;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  llm_calls: number;
  started_at: string;
  finished_at: string | null;
}

export interface AgentStep {
  id: UUID;
  agent: string;
  status: string;
  cycle: number;
  tokens_in: number;
  tokens_out: number;
  latency_ms: number | null;
  error: string | null;
  created_at: string;
}

export interface RunDetail extends AgentRun {
  steps: AgentStep[];
  output_summary: Record<string, unknown>;
}

export interface AgentSettings {
  max_ats_cycles: number;
  max_qc_retries: number;
  ats_target_score: number;
  max_jobs_per_run: number;
  max_documents_per_run: number;
  llm_mode: string;
}

export interface LlmSettings {
  mode: string;
  provider: string;
  model: string;
  base_url: string | null;
  api_key_masked: string | null;
  monthly_budget_usd: number;
  is_active: boolean;
}

export interface DashboardStats {
  jobs_found: number;
  jobs_compatible: number;
  companies_identified: number;
  cv_generated: number;
  letters_prepared: number;
  applications_sent: number;
  applications_answered: number;
  response_rate: number;
  best_matches: Match[];
}

export interface SourceSpec {
  key: string;
  label: string;
  access: string;
  automated: boolean;
  note?: string;
}

export interface SearchUrl {
  platform: string;
  label: string;
  url: string;
  access: string;
  category: string;
  note: string;
}