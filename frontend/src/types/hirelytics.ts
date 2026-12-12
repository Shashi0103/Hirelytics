export type ConfidenceLevel = "High" | "Medium" | "Low";
export type OutlookCategory = "Favourable" | "Competitive" | "Hard to fill";

export interface ClarificationQuestion {
  id: string;
  field:
    | "role"
    | "location"
    | "seniority"
    | "experience"
    | "work_mode"
    | "currency"
    | "additional_requirements";
  question: string;
  input_type: "radio" | "text";
  options: string[];
  required: boolean;
}

export interface StartAnalysisPayload {
  role: string;
  location: string;
  seniority?: string;
  experience?: string;
  work_mode?: string;
  currency?: string;
  additional_requirements?: string;
  target_postings?: number;
}

export interface AnalysisStartResponse {
  thread_id: string;
  status: string;
  current_stage: string;
  message: string;
}

export interface AnalysisStatusResponse {
  thread_id: string;
  status: "running" | "awaiting_clarification" | "completed" | "completed_with_warnings" | "failed";
  current_stage: string;
  completed_stages: string[];
  clarification_needed: boolean;
  clarification_questions: ClarificationQuestion[];
  postings_retrieved: number;
  unique_postings: number;
  retry_count: number;
  error_messages: string[];
  role: string;
  location: string;
  created_at: string;
  updated_at: string;
}

export interface JobPosting {
  id: string;
  title: string;
  company: string;
  location: string;
  description: string;
  salary_min: number | null;
  salary_max: number | null;
  currency: string | null;
  period: string;
  posted_date: string | null;
  source_url: string | null;
  source: string;
}

export interface EmployerCount {
  company: string;
  posting_count: number;
  share_pct: number;
}

export interface RecencyBucket {
  label: string;
  count: number;
}

export interface DemandAnalysis {
  total_unique_postings: number;
  posted_last_7_days: number;
  posted_last_30_days: number;
  top_employers: EmployerCount[];
  recency_distribution: RecencyBucket[];
  volume_note: string;
}

export interface CompensationAnalysis {
  currency: string;
  period: string;
  minimum_salary: number | null;
  maximum_salary: number | null;
  median_salary: number | null;
  q1_salary: number | null;
  q3_salary: number | null;
  middle_50_low: number | null;
  middle_50_high: number | null;
  salary_disclosing_postings: number;
  total_postings: number;
  salary_disclosure_pct: number;
  excluded_non_comparable_count: number;
  normalization_notes: string[];
}

export interface SkillInsight {
  skill: string;
  posting_count: number;
  percentage: number;
  confidence: ConfidenceLevel;
}

export interface MarketInsight {
  title: string;
  description: string;
  confidence: ConfidenceLevel;
  supporting_postings_count: number;
  supporting_evidence: string;
  source_references: string[];
}

export interface Recommendation {
  suggested_job_title: string;
  suggested_salary_band: string;
  top_skills_to_prioritize: string[];
  sourcing_strategy: string;
  rationale: string;
}

export interface HiringOutlook {
  category: OutlookCategory;
  one_line_reason: string;
  confidence: ConfidenceLevel;
  proxy_disclaimer: string;
}

export interface QARecord {
  question_id: string;
  field: string;
  question: string;
  answer: string;
}

export interface RunNotes {
  thread_id: string;
  generated_at: string;
  questions_asked: ClarificationQuestion[];
  answers_received: Record<string, string>;
  qa_history: QARecord[];
  search_queries_executed: string[];
  raw_postings_retrieved: number;
  unique_postings_analyzed: number;
  retry_count: number;
  batch_processing_used: boolean;
  batch_count: number;
  assumptions: string[];
  limitations: string[];
  errors: string[];
}

export interface HiringRequestSummary {
  role: string;
  location: string;
  seniority?: string | null;
  experience?: string | null;
  work_mode?: string | null;
  currency: string;
  additional_requirements?: string | null;
}

export interface TalentMarketBrief {
  hiring_request: HiringRequestSummary;
  executive_summary: string;
  demand_analysis: DemandAnalysis;
  compensation_analysis: CompensationAnalysis;
  skills: SkillInsight[];
  top_employers: EmployerCount[];
  market_insights: MarketInsight[];
  recommendations: Recommendation;
  hiring_outlook: HiringOutlook;
  run_notes: RunNotes;
  qa_history: QARecord[];
  postings_analyzed: number;
  assumptions: string[];
  data_sources: string[];
  limitations: string[];
  source_postings: JobPosting[];
  markdown_report: string;
}

export interface AnalysisSummaryItem {
  thread_id: string;
  role: string;
  location: string;
  currency: string;
  status: string;
  current_stage: string;
  postings_analyzed: number;
  median_salary: number | null;
  hiring_outlook: string | null;
  created_at: string;
  updated_at: string;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  gemini_configured: boolean;
  gemini_model: string;
  adzuna_configured: boolean;
  adzuna_country: string;
  checkpointer: string;
  details: {
    target_posting_count: number;
    max_search_retries: number;
    batch_size: number;
  };
}

export interface SavedReportRecord {
  thread_id: string;
  saved_at: string;
  brief: TalentMarketBrief;
}
