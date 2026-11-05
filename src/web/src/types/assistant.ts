export interface CitationItem {
  evidence_id: string;
  feature: string;
  observed_value: number | string;
  shap_value?: number;
  direction?: 'Tăng rủi ro' | 'Giảm rủi ro' | 'RISK_INCREASING' | 'RISK_DECREASING';
}

export interface AssistantMessage {
  id: string;
  sender: 'user' | 'assistant' | 'system';
  content: string;
  citations?: string[];
  citation_items?: CitationItem[];
  generation_method?: 'llm' | 'rule_template' | 'mock';
  latency_ms?: number;
  validation_status?: string;
  created_at: string;
}

export interface AssistantThread {
  id: string;
  title: string;
  student_id?: string;
  module_code?: string;
  presentation_code?: string;
  updated_at: string;
  message_count: number;
}

export interface AssistantContext {
  student_id: string;
  module_code: string;
  presentation_code: string;
  cutoff_day: number;
  risk_score: number;
  threshold: number;
}

export type FeedbackRating = 'THUMBS_UP' | 'THUMBS_DOWN';

export interface AssistantFeedback {
  message_id: string;
  rating: FeedbackRating;
  category?: 'HALLUCINATION' | 'HELPFUL' | 'WRONG_EVIDENCE' | 'TOO_LONG' | 'OTHER';
  comment?: string;
}
