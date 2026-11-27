import type { PredictionSummaryItem, RiskFactor } from "./types";

export const featureLabels: Record<string, string> = {
  gender: "Giới tính",
  region: "Khu vực",
  highest_education: "Học vấn cao nhất",
  imd_band: "Nhóm IMD",
  age_band: "Nhóm tuổi",
  num_of_prev_attempts: "Số lần học trước",
  studied_credits: "Số tín chỉ đăng ký",
  disability: "Thông tin khuyết tật",
  date_registration: "Ngày đăng ký",
  vle_total_clicks: "Tổng lượt tương tác LMS",
  vle_active_days: "Số ngày hoạt động LMS",
  vle_active_days_0_27: "Số ngày hoạt động LMS",
  vle_clicks_days_0_27: "Tổng lượt tương tác LMS",
  vle_clicks_week_1: "Lượt tương tác LMS tuần 1",
  vle_clicks_week_2: "Lượt tương tác LMS tuần 2",
  vle_clicks_week_3: "Lượt tương tác LMS tuần 3",
  vle_clicks_week_4: "Lượt tương tác LMS tuần 4",
  vle_distinct_resources: "Số tài nguyên đã truy cập",
  assess_submitted_count: "Số bài đã nộp",
  assess_cma_avg_score: "Điểm CMA trung bình",
  assess_avg_days_late: "Số ngày nộp trễ trung bình",
};

for (const activity of [
  "dataplus", "dualpane", "externalquiz", "forumng", "glossary", "homepage",
  "htmlactivity", "oucollaborate", "oucontent", "ouelluminate", "ouwiki",
  "page", "questionnaire", "quiz", "resource", "sharedsubpage", "subpage", "url"
]) {
  featureLabels[`vle_click_${activity}`] = `Lượt tương tác ${activity}`;
}

const featureUnits: Record<string, string> = {
  vle_active_days: "ngày",
  vle_active_days_0_27: "ngày",
  assess_cma_avg_score: "điểm",
  studied_credits: "tín chỉ",
  vle_total_clicks: "lượt",
  vle_clicks_days_0_27: "lượt",
  vle_clicks_week_1: "lượt",
  vle_clicks_week_2: "lượt",
  vle_clicks_week_3: "lượt",
  vle_clicks_week_4: "lượt",
  vle_distinct_resources: "tài nguyên",
  assess_submitted_count: "bài",
  assess_avg_days_late: "ngày",
  num_of_prev_attempts: "lần",
};

const educationLevelMap: Record<string, string> = {
  "Lower Than A Level": "Dưới trình độ A-Level",
  "A Level or Equivalent": "Trình độ A-Level hoặc tương đương",
  "HE Qualification": "Đã tốt nghiệp đại học/cao đẳng",
  "Post Graduate Qualification": "Sau đại học",
  "No Formal Quals": "Không có bằng cấp chính quy",
};

export function formatObservation(text: string): string {
  // Matches: feature = value [trong snapshot ngày 27.]
  const match = text.match(/^([a-zA-Z0-9_]+)\s*=\s*(.*?)(?:\s+trong snapshot.*)?$/i);
  if (!match) return text;

  const rawFeature = match[1].trim();
  let rawValue = match[2].trim().replace(/\.$/, "");

  const label = featureLabels[rawFeature] || rawFeature;
  const unit = featureUnits[rawFeature];

  if (rawFeature === "highest_education" && educationLevelMap[rawValue]) {
    rawValue = educationLevelMap[rawValue];
  } else {
    const num = Number(rawValue);
    if (!isNaN(num)) {
      rawValue = num.toString();
    }
  }

  if (unit) {
    return `${label}: ${rawValue} ${unit}`;
  }
  return `${label}: ${rawValue}`;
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
