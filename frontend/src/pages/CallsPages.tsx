import { CheckCircle2, Lock, PhoneOutgoing, Radio, RefreshCw, Volume2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { apiClient } from "../api/client";
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  formatDateTime,
  formatINR,
} from "../components/ui";
import { OutboundCallModal } from "../components/OutboundCallModal";
import { useRouter } from "../router";
import type {
  CallMediaAccess,
  CallRecord,
  CallbackRequest,
  Conversation,
  Customer,
  EligibilityApplication,
} from "../types/api";

export function CallManagementPage() {
  const { navigate } = useRouter();
  const [calls, setCalls] = useState<CallRecord[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCallModal, setShowCallModal] = useState(false);

  const loadCalls = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.listCalls({
        limit: 50,
        call_status: statusFilter || undefined,
      });
      setCalls(resp.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load calls.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void loadCalls();
  }, [loadCalls]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Call Management
          </h1>
          <p className="text-xs text-slate-500">
            Outbound qualification call records and status tracking
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="">All Call Statuses</option>
            <option value="INITIATED">Initiated</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="COMPLETED">Completed</option>
            <option value="FAILED">Failed</option>
            <option value="NO_ANSWER">No Answer</option>
          </select>
          <button
            type="button"
            onClick={() => setShowCallModal(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0B1736] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <PhoneOutgoing className="h-3.5 w-3.5" />
            New Voice Agent Call
          </button>
        </div>
      </div>

      <OutboundCallModal
        open={showCallModal}
        onClose={() => setShowCallModal(false)}
        onCallInitiated={() => void loadCalls()}
      />

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadCalls} />
      ) : calls.length === 0 ? (
        <EmptyState
          title="No call records"
          description="Outbound calls and Retell webhook call records will appear here."
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-3">Call ID</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Summary</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3 text-right">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {calls.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 font-mono text-slate-700">
                    {c.retell_call_id ?? c.id.slice(0, 8)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={c.call_status} />
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {c.call_duration !== null ? `${c.call_duration}s` : "—"}
                  </td>
                  <td className="max-w-xs truncate px-4 py-3 text-slate-600">
                    {c.call_summary ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {formatDateTime(c.created_at)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => navigate(`/calls/${c.id}`)}
                      className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-blue-600 hover:bg-blue-50"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

export function LiveCallMonitoringPage() {
  const [activeConvs, setActiveConvs] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadActive = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.listConversations({
        status: "ACTIVE",
        limit: 50,
      });
      setActiveConvs(resp.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load live calls.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadActive();
    const timer = window.setInterval(() => void loadActive(), 8000);
    return () => window.clearInterval(timer);
  }, [loadActive]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <Radio className="h-5 w-5 text-blue-600" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">
              Live Call Monitoring
            </h1>
            <p className="text-xs text-slate-500">
              Active voice qualification sessions (auto-refreshes every 8s)
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadActive()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {loading && activeConvs.length === 0 ? (
        <LoadingState message="Checking active calls..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadActive} />
      ) : activeConvs.length === 0 ? (
        <EmptyState
          title="No active calls right now"
          description="When an outbound Retell call is in progress, live question state and progress will appear here."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {activeConvs.map((conv) => (
            <Card key={conv.id} className="p-5">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-slate-800">
                  {conv.retell_call_id ?? conv.id.slice(0, 8)}
                </span>
                <StatusBadge status={conv.status} />
              </div>
              <div className="mt-3 space-y-1 text-xs text-slate-600">
                <div>Language: {conv.language.toUpperCase()}</div>
                <div>
                  Current Question:{" "}
                  <span className="font-medium text-slate-900">
                    {conv.current_question ?? "Evaluating"}
                  </span>
                </div>
                <div>Started: {formatDateTime(conv.started_at)}</div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function CallDetailPage({
  callId,
  adminKey,
}: {
  callId: string;
  adminKey: string;
}) {
  const [call, setCall] = useState<CallRecord | null>(null);
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [eligibility, setEligibility] = useState<EligibilityApplication | null>(null);
  const [callbacks, setCallbacks] = useState<CallbackRequest[]>([]);
  const [media, setMedia] = useState<CallMediaAccess | null>(null);
  const [mediaError, setMediaError] = useState<string | null>(null);
  const [manualKey, setManualKey] = useState(adminKey);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const callResp = await apiClient.getCall(callId);
      const c = callResp.data;
      setCall(c);

      const [convResp, eligResp, cbResp] = await Promise.all([
        apiClient.getConversation(c.conversation_id),
        apiClient.getConversationEligibility(c.conversation_id).catch(() => null),
        apiClient.listCallbacks({ limit: 50 }),
      ]);
      setConversation(convResp.data);
      setEligibility(eligResp?.data ?? null);
      setCallbacks(
        cbResp.data.filter((cb) => cb.conversation_id === c.conversation_id),
      );

      const custResp = await apiClient.getCustomer(convResp.data.customer_id);
      setCustomer(custResp.data);

      if (adminKey) {
        try {
          const mediaResp = await apiClient.getCallMediaAccess(callId, adminKey);
          setMedia(mediaResp.data);
          setMediaError(null);
        } catch (err) {
          setMediaError(
            err instanceof Error ? err.message : "Media authorization failed.",
          );
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load call detail.");
    } finally {
      setLoading(false);
    }
  }, [callId, adminKey]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleUnlockMedia = async () => {
    if (!manualKey.trim()) return;
    try {
      const resp = await apiClient.getCallMediaAccess(callId, manualKey.trim());
      setMedia(resp.data);
      setMediaError(null);
    } catch (err) {
      setMediaError(
        err instanceof Error ? err.message : "Invalid admin key.",
      );
    }
  };

  if (loading) return <LoadingState message="Loading call detail..." />;
  if (error || !call) {
    return <ErrorState message={error ?? "Call not found"} onRetry={loadDetail} />;
  }

  const checklistItems = eligibility
    ? [
        { label: "1. Property Type", value: eligibility.property_type, ok: eligibility.property_type !== "UNKNOWN" },
        { label: "2. Ownership Status", value: eligibility.ownership_status, ok: eligibility.ownership_status !== "UNKNOWN" },
        {
          label: "3. Original Documents",
          value:
            eligibility.original_documents_available === null
              ? "UNKNOWN"
              : eligibility.original_documents_available
                ? "Available"
                : "Not Available",
          ok: eligibility.original_documents_available !== null,
        },
        { label: "4. Requested Loan Amount", value: formatINR(eligibility.requested_loan_amount), ok: eligibility.requested_loan_amount !== null },
        { label: "5a. Occupation", value: eligibility.occupation, ok: eligibility.occupation !== "UNKNOWN" },
        { label: "5b. Income Mode", value: eligibility.income_mode, ok: eligibility.income_mode !== "UNKNOWN" },
        { label: "6. Estimated Market Value", value: formatINR(eligibility.estimated_market_value), ok: eligibility.estimated_market_value !== null },
        {
          label: "7. Requested Tenure",
          value: eligibility.requested_tenure_years !== null ? `${eligibility.requested_tenure_years} years` : "—",
          ok: eligibility.requested_tenure_years !== null,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Call Detail & Transcript
          </h1>
          <p className="text-xs text-slate-500">
            Call {call.retell_call_id ?? call.id} · Duration:{" "}
            {call.call_duration !== null ? `${call.call_duration}s` : "—"}
          </p>
        </div>
        <StatusBadge status={call.call_status} />
      </div>

      {/* Customer & Qualification Decision */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Customer Details
          </h2>
          {customer ? (
            <dl className="mt-3 grid grid-cols-2 gap-3 text-xs">
              <div>
                <dt className="text-slate-500">Name</dt>
                <dd className="font-medium text-slate-900">
                  {customer.customer_name}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Phone</dt>
                <dd className="font-mono text-slate-900">
                  {customer.phone_number_masked}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Language</dt>
                <dd className="uppercase text-slate-900">
                  {conversation?.language ?? customer.preferred_language}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Identity Status</dt>
                <dd className="mt-0.5">
                  <StatusBadge status={customer.identity_verification_status} />
                </dd>
              </div>
            </dl>
          ) : (
            <p className="mt-3 text-xs text-slate-500">Customer unavailable.</p>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Qualification Decision & Callbacks
          </h2>
          {eligibility ? (
            <div className="mt-3 space-y-2 text-xs">
              <div className="flex items-center gap-2">
                <span className="text-slate-500">Decision:</span>
                <StatusBadge status={eligibility.eligibility_status} />
              </div>
              {eligibility.disqualification_reason && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-rose-800">
                  <strong>Disqualification Reason:</strong>{" "}
                  {eligibility.disqualification_reason}
                </div>
              )}
              {callbacks.length > 0 && (
                <div className="pt-2">
                  <div className="font-medium text-slate-700">
                    Callback Referrals:
                  </div>
                  {callbacks.map((cb) => (
                    <div
                      key={cb.id}
                      className="mt-1 flex items-center justify-between rounded-md border border-slate-200 px-3 py-1.5"
                    >
                      <span>{cb.callback_type}</span>
                      <StatusBadge status={cb.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-500">
              No eligibility application linked.
            </p>
          )}
        </Card>
      </div>

      {/* 7-Question Eligibility Checklist */}
      {eligibility && (
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Eligibility Checklist & Field Values
          </h2>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {checklistItems.map((item) => (
              <div
                key={item.label}
                className="rounded-lg border border-slate-200 bg-slate-50/70 p-3"
              >
                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span>{item.label}</span>
                  <CheckCircle2
                    className={`h-3.5 w-3.5 ${
                      item.ok ? "text-emerald-600" : "text-slate-300"
                    }`}
                  />
                </div>
                <div className="mt-1 text-xs font-semibold text-slate-900">
                  {item.value}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Restricted Transcript & Recording Playback */}
      <Card className="p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">
            Authorized Transcript & Recording Playback
          </h2>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Lock className="h-3.5 w-3.5" />
            <span>Protected Media</span>
          </div>
        </div>

        {media ? (
          <div className="mt-4 space-y-4">
            {media.recording_url ? (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-slate-700">
                  <Volume2 className="h-4 w-4 text-blue-600" />
                  <span>Call Recording</span>
                </div>
                <audio controls src={media.recording_url} className="w-full" />
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                No recording available for this call.
              </p>
            )}
            <div>
              <div className="mb-1.5 text-xs font-medium text-slate-700">
                Transcript
              </div>
              <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 font-sans text-xs text-slate-800">
                {media.transcript ?? "No transcript recorded."}
              </pre>
            </div>
          </div>
        ) : (
          <div className="mt-4 space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="text-xs text-slate-600">
              Transcripts and call recordings are access-controlled. Enter your{" "}
              <code>ADMIN_API_KEY</code> to unlock playback.
            </p>
            <div className="flex flex-wrap gap-2">
              <input
                type="password"
                value={manualKey}
                onChange={(e) => setManualKey(e.target.value)}
                placeholder="Enter Admin API Key"
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
              />
              <button
                type="button"
                onClick={() => void handleUnlockMedia()}
                className="rounded-lg bg-[#0B1736] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                Unlock Media
              </button>
            </div>
            {mediaError && (
              <p className="text-xs font-medium text-rose-600">{mediaError}</p>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
