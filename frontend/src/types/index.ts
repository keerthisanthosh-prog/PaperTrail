export type PaperStatus =
  | "uploaded"
  | "extracting"
  | "analysing"
  | "completed"
  | "failed";

export interface ProcessingJob {
  id: string;
  paper_id: string;
  status: string;
  current_stage: string;
  completed_stages: string[];
  chunks_total: number;
  chunks_completed: number;
  ai_requests_count: number;
  extraction_time_ms: number;
  ai_time_ms: number;
  total_time_ms: number;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface PaperSummary {
  id: string;
  title: string;
  filename: string;
  file_size_bytes: number;
  page_count: number;
  status: PaperStatus;
  processing_stage: string;
  error_message: string;
  is_scanned: boolean;
  uploaded_at: string;
  updated_at: string;
}

export interface PaperDetail extends PaperSummary {
  file_hash: string;
  job: ProcessingJob | null;
}

export interface PaperPage {
  page_number: number;
  text_content: string;
  char_count: number;
}

export interface EvidenceItem {
  id: string;
  section_category: string;
  claim: string;
  page_number: number | null;
  passage: string;
  verification_status: "verified" | "partial" | "unverified";
  source_type: "author_stated" | "ai_inferred";
}

export interface ResearchOverview {
  research_problem: string;
  research_objective: string;
  main_contribution: string;
  research_domain: string;
}

export interface MethodologyProfileData {
  research_design: string;
  proposed_methodology: string;
  algorithms_or_techniques: string[];
  dataset_name: string;
  dataset_source: string;
  dataset_size: string;
  preprocessing_techniques: string[];
  experimental_setup: string;
}

export interface EvaluationData {
  evaluation_metrics: string[];
  baseline_methods: string[];
  experimental_results: string;
  performance_observations: string;
}

export interface LimitationsData {
  author_stated_limitations: string[];
  future_directions_by_authors: string[];
  ai_inferred_observations: string[];
}

export interface MethodologyProfileResponse {
  paper_id: string;
  overview: ResearchOverview;
  methodology: MethodologyProfileData;
  evaluation: EvaluationData;
  limitations: LimitationsData;
  evidence: EvidenceItem[];
  ai_provider: string;
  ai_model: string;
  created_at: string;
  updated_at: string;
}

export type ReproducibilityStatus =
  | "available"
  | "partially_specified"
  | "not_specified"
  | "not_applicable";

export interface ReproducibilityCriterion {
  key: string;
  criterion: string;
  status: ReproducibilityStatus;
  details: string;
  evidence_passage: string;
  page_number: number | null;
}

export interface ReproducibilityAuditResponse {
  paper_id: string;
  criteria: ReproducibilityCriterion[];
  summary_note: string;
  created_at: string;
  updated_at: string;
}

export type ComparabilityLevel =
  | "directly_comparable"
  | "partially_comparable"
  | "not_directly_comparable";

export interface PaperComparisonEntry {
  paper_id: string;
  paper_title: string;
  research_objective: string;
  research_methodology: string;
  algorithms: string[];
  datasets: string;
  dataset_sizes: string;
  preprocessing_techniques: string[];
  experimental_conditions: string;
  evaluation_metrics: string[];
  baseline_methods: string[];
  results: string;
  author_stated_limitations: string[];
}

export interface ComparabilityAssessment {
  overall_label: ComparabilityLevel;
  explanation: string;
  incompatibility_reasons: string[];
  shared_conditions: string[];
  methodological_differences: string[];
  ranking_warning: string;
}

export interface ComparisonResponse {
  id: string;
  paper_ids: string[];
  papers: PaperComparisonEntry[];
  comparability: ComparabilityAssessment;
  key_similarities: string[];
  key_differences: string[];
  ai_provider: string;
  ai_model: string;
  created_at: string;
}

export interface GapEvidenceRef {
  paper_id: string;
  paper_title: string;
  page_number: number | null;
  passage: string;
}

export interface ResearchGapItem {
  title: string;
  category: string;
  classification: "evidence_supported" | "ai_suggested";
  description: string;
  why_opportunity: string;
  supporting_papers: string[];
  evidence_refs: GapEvidenceRef[];
}

export interface ResearchGapResponse {
  id: string;
  paper_ids: string[];
  repeated_limitations: string[];
  commonly_used_datasets: string[];
  frequently_used_algorithms: string[];
  underexplored_approaches: string[];
  missing_or_limited_evaluations: string[];
  methodological_differences: string[];
  gaps: ResearchGapItem[];
  scope_disclaimer: string;
  ai_provider: string;
  ai_model: string;
  created_at: string;
}

export interface ReportResponse {
  id: string;
  title: string;
  report_type: "single_paper" | "cross_paper" | "full_portfolio";
  paper_ids: string[];
  comparison_id: string | null;
  gap_analysis_id: string | null;
  markdown_content: string;
  has_pdf: boolean;
  created_at: string;
}

export interface HealthStatus {
  status: string;
  ai_provider: string;
  ai_model: string;
  ai_configured: boolean;
  ai_message: string;
}

export type PrimarySection =
  | "library"
  | "workspace"
  | "compare"
  | "gaps"
  | "reports";
