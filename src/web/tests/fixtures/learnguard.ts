import type {
  AdvisorBrief,
  CaseDecision,
  CohortInfo,
  CohortSummaryResponse,
  Intervention,
  PredictionSummaryItem,
  RiskPrediction,
} from "../../src/lib/types";

export const cohort: CohortInfo = {
  cohort_id: "AAA|2014J",
  code_module: "AAA",
  code_presentation: "2014J",
  total_count: 3,
  ready_count: 2,
  high_risk_count: 1,
  is_demo: false,
  model_version: "fixture-model",
};

export const prediction: RiskPrediction = {
  prediction_id: "pred-1",
  student_key: { id_student: "100001", code_module: "AAA", code_presentation: "2014J" },
  cutoff_day: 27,
  status: "READY",
  model_version: "fixture-model",
  feature_snapshot_id: "snapshot-1",
  risk_score: 0.82,
  predicted_label: 1,
  threshold: 0.50,
  risk_factors: [
    {
      feature: "vle_total_clicks",
      observed_value: 12,
      shap_value: 0.23,
      evidence_id: "ev-vle-1",
      source_table: "studentVle",
      unit: "lượt click",
    },
    {
      feature: "assess_cma_avg_score",
      observed_value: 40,
      shap_value: 0.12,
      evidence_id: "ev-assess-2",
      source_table: "studentAssessment",
      unit: "điểm",
      temporal_leakage_warning: "Chưa rõ ngày công bố điểm.",
    },
  ],
  limitations: ["Dữ liệu chốt cuối ngày 27"],
  is_demo: false,
};

export const lowRiskPrediction: RiskPrediction = {
  ...prediction,
  prediction_id: "pred-2",
  student_key: { ...prediction.student_key, id_student: "100002" },
  risk_score: 0.21,
  predicted_label: 0,
  risk_factors: [],
};

export const insufficientPrediction: RiskPrediction = {
  ...prediction,
  prediction_id: "pred-3",
  student_key: { ...prediction.student_key, id_student: "100003" },
  status: "INSUFFICIENT_DATA",
  risk_score: null,
  threshold: null,
  predicted_label: null,
  risk_factors: [],
};

export function summaryItem(item: RiskPrediction): PredictionSummaryItem {
  return {
    prediction_id: item.prediction_id,
    student_key: item.student_key,
    cutoff_day: item.cutoff_day,
    status: item.status,
    model_version: item.model_version,
    risk_score: item.risk_score,
    predicted_label: item.predicted_label,
    threshold: item.threshold,
    is_demo: item.is_demo,
    has_brief: item.prediction_id === prediction.prediction_id,
    brief_status: item.prediction_id === prediction.prediction_id ? "BRIEF_FALLBACK" : null,
    latest_case_disposition: null,
  };
}

export function summary(items: PredictionSummaryItem[] = [summaryItem(prediction)]): CohortSummaryResponse {
  return {
    items,
    total: 3,
    page: 1,
    page_size: 20,
    total_pages: 1,
    stats: {
      total: 3,
      ready_count: 2,
      high_risk_count: 1,
      insufficient_data_count: 1,
      failed_count: 0,
      is_demo: false,
    },
  };
}

export const brief: AdvisorBrief = {
  brief_id: "brief-1",
  prediction_id: prediction.prediction_id,
  status: "BRIEF_FALLBACK",
  version: 1,
  summary: "Sinh viên cần được cố vấn xem xét.",
  observations: [{ text: "Tương tác VLE thấp.", evidence_refs: ["ev-vle-1"] }],
  uncertainties: ["Điểm bài tập có thể công bố sau mốc dự báo."],
  suggested_support_options: ["Liên hệ sinh viên để trao đổi."],
  generation_method: "rules",
  latest_review: null,
  revised_text: null,
};

export const caseDecision: CaseDecision = {
  decision_id: "decision-1",
  prediction_id: prediction.prediction_id,
  disposition: "intervene",
  actor_id: "advisor-1",
  reason: "Cần hỗ trợ học tập",
  action_owner: "advisor-1",
  follow_up_day: "35",
  created_at: "2026-11-04T00:00:00Z",
};

export const intervention: Intervention = {
  intervention_id: "intervention-1",
  decision_id: caseDecision.decision_id,
  action: "Hẹn gặp sinh viên",
  status: "OPEN",
  owner: "advisor-1",
  created_at: "2026-11-04T00:00:00Z",
  follow_ups: [],
};

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}
