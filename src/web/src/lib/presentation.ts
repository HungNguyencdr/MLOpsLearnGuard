import type { PredictionSummaryItem, RiskFactor } from "./types";

export const featureLabels: Record<string, string> = {
  vle_clicks_days_0_27: "Tổng lượt tương tác LMS",
  vle_active_days_0_27: "Số ngày hoạt động trên LMS",
  vle_clicks_week_1: "Lượt tương tác tuần 1",
  vle_clicks_week_2: "Lượt tương tác tuần 2",
  vle_clicks_week_3: "Lượt tương tác tuần 3",
  vle_clicks_week_4: "Lượt tương tác tuần 4",
};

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
