export type Language = "en" | "hi";
export type IdentityVerificationStatus = "PENDING" | "VERIFIED" | "FAILED";
export type ConversationStatus =
  | "CREATED"
  | "ACTIVE"
  | "COMPLETED"
  | "INTERRUPTED"
  | "FAILED";
export type CallStatus =
  | "INITIATED"
  | "IN_PROGRESS"
  | "COMPLETED"
  | "FAILED"
  | "NO_ANSWER";
export type EligibilityStatus =
  | "IN_PROGRESS"
  | "QUALIFIED"
  | "DISQUALIFIED"
  | "LOAN_TRANSFER"
  | "PENDING_INFORMATION";
export type CallbackStatus =
  | "PENDING"
  | "SCHEDULED"
  | "COMPLETED"
  | "CANCELLED";

export interface ApiEnvelope<T> {
  success: boolean;
  data: T;
  message: string | null;
}

export interface PaginatedMeta {
  total: number;
  limit: number;
  offset: number;
}

export interface PaginatedEnvelope<T> {
  success: boolean;
  data: T[];
  meta: PaginatedMeta;
}

export interface HealthStatus {
  status: "ok" | "degraded";
  service: string;
  environment: string;
  database: "connected" | "unavailable" | "not_checked";
}

export interface Customer {
  id: string;
  customer_name: string;
  phone_number_masked: string;
  preferred_language: Language;
  identity_verification_status: IdentityVerificationStatus;
  created_at: string;
  updated_at: string;
}

export interface CustomerCreatePayload {
  customer_name: string;
  phone_number: string;
  preferred_language: Language;
  identity_verification_status?: IdentityVerificationStatus;
}

export interface Conversation {
  id: string;
  customer_id: string;
  retell_call_id: string | null;
  status: ConversationStatus;
  current_question: string | null;
  language: Language;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EligibilityApplication {
  id: string;
  conversation_id: string;
  property_type: string;
  ownership_status: string;
  original_documents_available: boolean | null;
  requested_loan_amount: string | null;
  occupation: string;
  income_mode: string;
  estimated_market_value: string | null;
  requested_tenure_years: number | null;
  eligibility_status: EligibilityStatus;
  disqualification_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface CallRecord {
  id: string;
  conversation_id: string;
  retell_call_id: string | null;
  call_status: CallStatus;
  call_duration: number | null;
  has_transcript: boolean;
  has_recording: boolean;
  call_summary: string | null;
  created_at: string;
}

export interface CallMediaAccess {
  id: string;
  conversation_id: string;
  transcript: string | null;
  recording_url: string | null;
  call_summary: string | null;
}

export interface CallbackRequest {
  id: string;
  customer_id: string;
  conversation_id: string;
  callback_type: string;
  preferred_callback_time: string | null;
  status: CallbackStatus;
  notes: string | null;
  created_at: string;
}

export interface DailyCallMetric {
  date: string;
  total_calls: number;
  completed_calls: number;
  avg_duration_seconds: number | null;
}

export interface AuditActivityItem {
  id: string;
  conversation_id: string;
  event_type: string;
  actor: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AnalyticsOverview {
  total_customers: number;
  total_conversations: number;
  total_calls: number;
  total_callback_requests: number;
  pending_callbacks: number;
  qualification_conversion_rate: number;
  average_call_duration_seconds: number | null;
  conversations_by_status: Record<string, number>;
  eligibility_by_status: Record<string, number>;
  calls_by_status: Record<string, number>;
  daily_calling_activity: DailyCallMetric[];
  recent_activity: AuditActivityItem[];
}

export interface RetellAgentConfig {
  agent_id: string | null;
  agent_name: string;
  agent_gender: string;
  language: Language;
  voice_id: string;
  supported_languages: string[];
  webhook_url: string | null;
  dynamic_variables: string[];
  custom_functions: Array<{
    name: string;
    description: string;
    url: string;
  }>;
  system_prompt?: string;
}

export interface RetellStatus {
  configured: boolean;
  agent_id_set: boolean;
  from_number_set: boolean;
  agent_name: string;
  agent_gender: string;
  voice_id_en: string;
  voice_id_hi: string;
  data_retention_days: number;
}

export interface TestAgentResult {
  extracted_fields: Record<string, { value: string; confidence: string }>;
  loan_transfer_detected: boolean;
  busy_detected: boolean;
  yes_no_answer: boolean | null;
  is_uncertain_utterance: boolean;
}
