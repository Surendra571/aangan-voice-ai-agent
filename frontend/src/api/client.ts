import type {
  AnalyticsOverview,
  ApiEnvelope,
  CallMediaAccess,
  CallRecord,
  CallbackRequest,
  CallbackStatus,
  Conversation,
  Customer,
  CustomerCreatePayload,
  EligibilityApplication,
  EligibilityStatus,
  HealthStatus,
  Language,
  PaginatedEnvelope,
  RetellAgentConfig,
  RetellStatus,
  TestAgentResult,
} from "../types/api";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code: string | undefined;
    try {
      const errBody = (await response.json()) as {
        detail?: string;
        error?: { code?: string; message?: string };
      };
      message = errBody.error?.message ?? errBody.detail ?? message;
      code = errBody.error?.code;
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(message, response.status, code);
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: () => request<HealthStatus>("/health"),
  getReadiness: () => request<HealthStatus>("/ready"),

  getAnalyticsOverview: () =>
    request<ApiEnvelope<AnalyticsOverview>>("/analytics/overview"),

  listCustomers: (params?: {
    limit?: number;
    offset?: number;
    preferred_language?: string;
    identity_verification_status?: string;
    search?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset !== undefined) q.set("offset", String(params.offset));
    if (params?.preferred_language)
      q.set("preferred_language", params.preferred_language);
    if (params?.identity_verification_status)
      q.set(
        "identity_verification_status",
        params.identity_verification_status,
      );
    if (params?.search) q.set("search", params.search);
    const qs = q.toString();
    return request<PaginatedEnvelope<Customer>>(
      `/customers${qs ? `?${qs}` : ""}`,
    );
  },

  getCustomer: (id: string) =>
    request<ApiEnvelope<Customer>>(`/customers/${id}`),

  createCustomer: (payload: CustomerCreatePayload) =>
    request<ApiEnvelope<Customer>>("/customers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listConversations: (params?: {
    limit?: number;
    offset?: number;
    status?: string;
    customer_id?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset !== undefined) q.set("offset", String(params.offset));
    if (params?.status) q.set("status", params.status);
    if (params?.customer_id) q.set("customer_id", params.customer_id);
    const qs = q.toString();
    return request<PaginatedEnvelope<Conversation>>(
      `/conversations${qs ? `?${qs}` : ""}`,
    );
  },

  getConversation: (id: string) =>
    request<ApiEnvelope<Conversation>>(`/conversations/${id}`),

  getConversationEligibility: (conversationId: string) =>
    request<ApiEnvelope<EligibilityApplication>>(
      `/conversations/${conversationId}/eligibility`,
    ),

  listEligibility: (params?: {
    limit?: number;
    offset?: number;
    eligibility_status?: EligibilityStatus;
  }) => {
    const q = new URLSearchParams();
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset !== undefined) q.set("offset", String(params.offset));
    if (params?.eligibility_status)
      q.set("eligibility_status", params.eligibility_status);
    const qs = q.toString();
    return request<PaginatedEnvelope<EligibilityApplication>>(
      `/eligibility${qs ? `?${qs}` : ""}`,
    );
  },

  getEligibilityById: (id: string) =>
    request<ApiEnvelope<EligibilityApplication>>(`/eligibility/${id}`),

  listCalls: (params?: {
    limit?: number;
    offset?: number;
    call_status?: string;
    conversation_id?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset !== undefined) q.set("offset", String(params.offset));
    if (params?.call_status) q.set("call_status", params.call_status);
    if (params?.conversation_id)
      q.set("conversation_id", params.conversation_id);
    const qs = q.toString();
    return request<PaginatedEnvelope<CallRecord>>(`/calls${qs ? `?${qs}` : ""}`);
  },

  getCall: (id: string) => request<ApiEnvelope<CallRecord>>(`/calls/${id}`),

  getCallMediaAccess: (id: string, adminKey: string) =>
    request<ApiEnvelope<CallMediaAccess>>(`/calls/${id}/media-access`, {
      headers: { "X-Admin-Key": adminKey },
    }),

  initiateOutboundCall: (
    customerId: string,
    language?: Language,
    scenarioId?: string,
  ) =>
    request<
      ApiEnvelope<{
        conversation_id: string;
        call_record_id: string;
        retell_call_id: string;
      }>
    >("/calls/outbound", {
      method: "POST",
      body: JSON.stringify({
        customer_id: customerId,
        language,
        authorized: true,
        ...(scenarioId ? { scenario_id: scenarioId } : {}),
      }),
    }),

  listCallbacks: (params?: {
    limit?: number;
    offset?: number;
    status?: CallbackStatus;
    callback_type?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.limit) q.set("limit", String(params.limit));
    if (params?.offset !== undefined) q.set("offset", String(params.offset));
    if (params?.status) q.set("status", params.status);
    if (params?.callback_type) q.set("callback_type", params.callback_type);
    const qs = q.toString();
    return request<PaginatedEnvelope<CallbackRequest>>(
      `/callbacks${qs ? `?${qs}` : ""}`,
    );
  },

  updateCallbackStatus: (
    id: string,
    status: CallbackStatus,
    notes?: string,
  ) =>
    request<ApiEnvelope<CallbackRequest>>(`/callbacks/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status, notes }),
    }),

  getRetellConfig: (language: Language = "en") =>
    request<ApiEnvelope<RetellAgentConfig>>(
      `/retell/agent-config?language=${language}`,
    ),

  getRetellStatus: () => request<ApiEnvelope<RetellStatus>>("/retell/status"),

  testAgentUtterance: (utterance: string, current_question?: string) =>
    request<ApiEnvelope<TestAgentResult>>("/retell/test-agent", {
      method: "POST",
      body: JSON.stringify({ utterance, current_question }),
    }),
};
