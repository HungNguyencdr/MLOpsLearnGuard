import type { PredictionSummaryItem, RiskFactor } from "./types";

export const featureLabels: Record<string, string> = {
  gender: "Giới tính", region: "Khu vực", highest_education: "Học vấn cao nhất",
  imd_band: "Nhóm IMD", age_band: "Nhóm tuổi",
  num_of_prev_attempts: "Số lần học trước", studied_credits: "Số tín chỉ đăng ký",
  disability: "Thông tin khuyết tật", date_registration: "Ngày đăng ký",
  vle_total_clicks: "Tổng lượt tương tác LMS", vle_active_days: "Số ngày hoạt động LMS",
  vle_distinct_resources: "Số tài nguyên đã truy cập",
  assess_submitted_count: "Số bài đã nộp", assess_avg_score: "Điểm bài tập trung bình",
  assess_avg_days_late: "Số ngày nộp trễ trung bình",
};

for (const activity of ["dataplus", "dualpane", "externalquiz", "forumng", "glossary", "homepage", "htmlactivity", "oucollaborate", "oucontent", "ouelluminate", "ouwiki", "page", "questionnaire", "quiz", "resource", "sharedsubpage", "subpage", "url"]) {
  featureLabels[`vle_click_${activity}`] = `Lượt tương tác ${activity}`;
}

export function riskPercent(score: number | null | undefined): string {
  return score == null ? "—" : `${Math.round(score * 100)}%`;
}

export function predictionLabel(item: Pick<PredictionSummaryItem, "status" | "predicted_label">): string {
  if (item.status === "INSUFFICIENT_DATA") return "Thiếu dữ liệu";
  if (item.status === "PREDICTION_FAILED") return "Dự báo lỗi";
  return item.predicted_label === 1 ? "Vượt ngưỡng" : "Dưới ngưỡng";
}

export function featureLabel(factor: Pick<RiskFactor, "feature">): string {
  return featureLabels[factor.feature] || factor.feature;
}
