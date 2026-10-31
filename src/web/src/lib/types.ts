export interface StudentKey {
  id_student: string;
  code_module: string;
  code_presentation: string;
}

export interface RiskFactor {
  feature: string;
  observed_value: number | string | null;
  shap_value: number;
  evidence_id: string;
  source_refs?: string[];
  feature_name_vi?: string;
  source_table?: string;
  observation_window?: string;
  aggregation?: string;
  unit?: string;
  temporal_leakage_warning?: string | null;
  risk_direction?: "increases_risk" | "decreases_risk";
}

export interface RiskPrediction {
  prediction_id: string;
  student_key: StudentKey;
  cutoff_day: number;
  status: "READY" | "INSUFFICIENT_DATA" | "PREDICTION_FAILED";
  model_version: string;
  feature_snapshot_id: string;
  risk_score: number | null;
  predicted_label: number | null;
  threshold: number | null;
  risk_factors: RiskFactor[];
  limitations: string[];
  is_demo: boolean;
}

export interface PredictionSummaryItem {
  prediction_id: string;
  student_key: StudentKey;
  cutoff_day: number;
  status: RiskPrediction["status"];
  model_version: string;
  risk_score: number | null;
  predicted_label: number | null;
  threshold: number | null;
  is_demo: boolean;
  has_brief: boolean;
  brief_status: string | null;
  latest_case_disposition: "monitor" | "intervene" | "dismiss" | null;
}

export interface CohortStats {
  total: number;
  ready_count: number;
  high_risk_count: number;
  insufficient_data_count: number;
  failed_count: number;
  is_demo: boolean;
}

export interface CohortSummaryResponse {
  items: PredictionSummaryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  stats: CohortStats;
}

export interface CohortInfo {
  cohort_id: string;
  code_module: string;
  code_presentation: string;
  total_count: number;
  ready_count: number;
  high_risk_count: number;
  is_demo: boolean;
  model_version: string;
}

export interface AdvisorReview {
  decision: "approve" | "edit" | "reject";
  edited_text?: string | null;
  actor_id?: string;
  reason?: string;
  created_at?: string;
}

export interface AdvisorBrief {
  brief_id: string;
  prediction_id: string;
  status: "BRIEF_VALIDATED" | "BRIEF_FALLBACK" | "BRIEF_FAILED";
  version: number;
  summary: string;
  observations: Array<{ text: string; evidence_refs: string[] }>;
  uncertainties: string[];
  suggested_support_options: string[];
  generation_method: string;
  latest_review?: AdvisorReview | null;
  revised_text?: string | null;
}

export interface CaseDecision {
  decision_id: string;
  prediction_id: string;
  disposition: "monitor" | "intervene" | "dismiss";
  actor_id: string;
  reason: string;
  action_owner: string | null;
  follow_up_day: string | null;
  created_at: string;
}

export interface FollowUp {
  follow_up_id: string;
  intervention_id: string;
  note: string;
  created_at: string;
}

export interface Intervention {
  intervention_id: string;
  decision_id: string;
  action: string;
  status: string;
  owner: string;
  created_at: string;
  follow_ups?: FollowUp[];
}

export interface ApiClientError {
  status: number;
  error: string;
  detail?: string;
  requestId?: string;
  current_version?: number;
}
