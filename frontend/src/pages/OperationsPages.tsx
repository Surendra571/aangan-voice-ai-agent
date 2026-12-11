import { Bot, CheckCircle2, Play, Shield, XCircle } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient } from "../api/client";
import {
  Card,
  EmptyState,
  ErrorState,
  KpiCard,
  LoadingState,
  StatusBadge,
  formatDateTime,
} from "../components/ui";
import type {
  AnalyticsOverview,
  CallbackRequest,
  CallbackStatus,
  HealthStatus,
  Language,
  RetellAgentConfig,
  RetellStatus,
  TestAgentResult,
} from "../types/api";

export function VoiceAgentConfigPage() {
  const [lang, setLang] = useState<Language>("en");
  const [config, setConfig] = useState<RetellAgentConfig | null>(null);
  const [retellStatus, setRetellStatus] = useState<RetellStatus | null>(null);
  const [promptDraft, setPromptDraft] = useState("");
  const [agentName, setAgentName] = useState("");
  const [agentGender, setAgentGender] = useState("female");
  const [voiceId, setVoiceId] = useState("");
  const [savedNote, setSavedNote] = useState<string | null>(null);

  const [testUtterance, setTestUtterance] = useState(
    "Residential house in my sole name, original documents available, need 45 lakh for 10 years.",
  );
  const [testResult, setTestResult] = useState<TestAgentResult | null>(null);
  const [testing, setTesting] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadConfig = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cfgResp, stResp] = await Promise.all([
        apiClient.getRetellConfig(lang),
        apiClient.getRetellStatus(),
      ]);
      setConfig(cfgResp.data);
      setRetellStatus(stResp.data);
      setAgentName(cfgResp.data.agent_name);
      setAgentGender(cfgResp.data.agent_gender);
      setVoiceId(cfgResp.data.voice_id);
      setPromptDraft(cfgResp.data.system_prompt ?? "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load agent config.");
    } finally {
      setLoading(false);
    }
  }, [lang]);

  useEffect(() => {
    void loadConfig();
  }, [loadConfig]);

  const handleTestAgent = async (e: FormEvent) => {
    e.preventDefault();
    if (!testUtterance.trim()) return;
    setTesting(true);
    try {
      const resp = await apiClient.testAgentUtterance(testUtterance);
      setTestResult(resp.data);
    } finally {
      setTesting(false);
    }
  };

  if (loading) return <LoadingState message="Loading Retell agent configuration..." />;
  if (error || !config) {
    return <ErrorState message={error ?? "Unable to load agent config"} onRetry={loadConfig} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Bot className="h-5 w-5 text-blue-600" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">
              Voice Agent Configuration
            </h1>
            <p className="text-xs text-slate-500">
              Retell native prompt-based agent, voice persona, and custom function tools
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs">
          {retellStatus?.configured ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" /> Retell Connected
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 font-medium text-amber-800">
              <XCircle className="h-3.5 w-3.5" /> Retell Not Configured
            </span>
          )}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">
            Persona & Voice Settings
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Agent Name
              </label>
              <input
                type="text"
                value={agentName}
                onChange={(e) => setAgentName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Agent Gender
              </label>
              <select
                value={agentGender}
                onChange={(e) => setAgentGender(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="female">Female</option>
                <option value="male">Male</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Active Language
              </label>
              <select
                value={lang}
                onChange={(e) => setLang(e.target.value as Language)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="en">English (en)</option>
                <option value="hi">Hindi (hi)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Retell Voice ID
              </label>
              <input
                type="text"
                value={voiceId}
                onChange={(e) => setVoiceId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-xs"
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            <span className="text-[11px] text-slate-500">
              {config.custom_functions.length} custom functions registered
            </span>
            <button
              type="button"
              onClick={() =>
                setSavedNote(
                  "Draft updated in workspace preview. Sync environment/Retell dashboard values for production.",
                )
              }
              className="rounded-lg bg-[#0B1736] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
            >
              Apply Preview
            </button>
          </div>
          {savedNote && (
            <p className="text-xs text-blue-700">{savedNote}</p>
          )}
        </Card>

        {/* Test Agent Simulator */}
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">
            Test Agent (Dry-Run Extraction Simulator)
          </h2>
          <p className="text-xs text-slate-500">
            Simulates deterministic field extraction and intent detection without placing a live phone call.
          </p>
          <form onSubmit={handleTestAgent} className="space-y-3">
            <textarea
              rows={3}
              value={testUtterance}
              onChange={(e) => setTestUtterance(e.target.value)}
              className="w-full rounded-lg border border-slate-300 p-2.5 text-xs"
            />
            <button
              type="submit"
              disabled={testing}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
            >
              <Play className="h-3.5 w-3.5" />
              {testing ? "Testing..." : "Run Extraction Test"}
            </button>
          </form>

          {testResult && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5">
              <div className="font-semibold text-slate-800">
                Extracted Fields ({Object.keys(testResult.extracted_fields).length}):
              </div>
              {Object.entries(testResult.extracted_fields).map(([k, v]) => (
                <div key={k} className="flex justify-between font-mono text-[11px]">
                  <span>{k}</span>
                  <span>
                    {v.value} ({v.confidence})
                  </span>
                </div>
              ))}
              <div className="pt-1 text-[11px] text-slate-600">
                Loan Transfer: {String(testResult.loan_transfer_detected)} · Busy:{" "}
                {String(testResult.busy_detected)} · Uncertain:{" "}
                {String(testResult.is_uncertain_utterance)}
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* System Prompt Editor */}
      <Card className="p-5">
        <h2 className="text-sm font-semibold text-slate-900">
          System Prompt (prompts/system_prompt.md)
        </h2>
        <textarea
          rows={14}
          value={promptDraft}
          onChange={(e) => setPromptDraft(e.target.value)}
          className="mt-3 w-full rounded-lg border border-slate-300 bg-slate-50 p-3 font-mono text-xs text-slate-800"
        />
      </Card>
    </div>
  );
}

export function CallbackManagementPage() {
  const [callbacks, setCallbacks] = useState<CallbackRequest[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCallbacks = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.listCallbacks({
        limit: 50,
        status: (statusFilter as CallbackStatus) || undefined,
      });
      setCallbacks(resp.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load callbacks.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void loadCallbacks();
  }, [loadCallbacks]);

  const handleStatusUpdate = async (id: string, status: CallbackStatus) => {
    await apiClient.updateCallbackStatus(id, status);
    await loadCallbacks();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Callback Management
          </h1>
          <p className="text-xs text-slate-500">
            Senior loan expert referrals, loan transfer specialists, and busy-customer callbacks
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending</option>
          <option value="SCHEDULED">Scheduled</option>
          <option value="COMPLETED">Completed</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadCallbacks} />
      ) : callbacks.length === 0 ? (
        <EmptyState
          title="No callback requests"
          description="Qualified leads, loan transfers, and busy-customer callbacks will appear here."
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Notes</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {callbacks.map((cb) => (
                <tr key={cb.id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {cb.callback_type.replace(/_/g, " ")}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={cb.status} />
                  </td>
                  <td className="max-w-xs truncate px-4 py-3 text-slate-600">
                    {cb.notes ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {formatDateTime(cb.created_at)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => void handleStatusUpdate(cb.id, "SCHEDULED")}
                        className="rounded border border-slate-200 px-2 py-1 text-[11px] hover:bg-slate-100"
                      >
                        Schedule
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleStatusUpdate(cb.id, "COMPLETED")}
                        className="rounded bg-emerald-600 px-2 py-1 text-[11px] font-medium text-white hover:bg-emerald-700"
                      >
                        Complete
                      </button>
                    </div>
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

export function AnalyticsReportingPage() {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.getAnalyticsOverview();
      setOverview(resp.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  if (loading) return <LoadingState message="Loading analytics..." />;
  if (error || !overview) {
    return <ErrorState message={error ?? "Analytics unavailable"} onRetry={loadAnalytics} />;
  }

  const eligChart = Object.entries(overview.eligibility_by_status).map(
    ([status, count]) => ({ status: status.replace(/_/g, " "), count }),
  );
  const callChart = Object.entries(overview.calls_by_status).map(
    ([status, count]) => ({ status: status.replace(/_/g, " "), count }),
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">
          Analytics & Reporting
        </h1>
        <p className="text-xs text-slate-500">
          PostgreSQL-backed conversion funnel, eligibility outcomes, and call performance
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Customers" value={overview.total_customers} />
        <KpiCard label="Total Conversations" value={overview.total_conversations} />
        <KpiCard
          label="Conversion Rate"
          value={`${overview.qualification_conversion_rate}%`}
        />
        <KpiCard
          label="Avg Call Duration"
          value={
            overview.average_call_duration_seconds !== null
              ? `${overview.average_call_duration_seconds}s`
              : "—"
          }
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Eligibility Status Breakdown
          </h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={eligChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="status" tick={{ fontSize: 10, fill: "#64748b" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0B1736" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Call Status Breakdown
          </h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={callChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="status" tick={{ fontSize: 10, fill: "#64748b" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
}

export function SettingsIntegrationsPage({
  adminKey,
  onSaveAdminKey,
}: {
  adminKey: string;
  onSaveAdminKey: (key: string) => void;
}) {
  const [retellStatus, setRetellStatus] = useState<RetellStatus | null>(null);
  const [readiness, setReadiness] = useState<HealthStatus | null>(null);
  const [keyInput, setKeyInput] = useState(adminKey);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    void Promise.all([
      apiClient.getRetellStatus().then((r) => setRetellStatus(r.data)),
      apiClient.getReadiness().then((r) => setReadiness(r)).catch(() => null),
    ]);
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">
          Settings & Integrations
        </h1>
        <p className="text-xs text-slate-500">
          Retell AI connectivity, database readiness, and media access controls
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Shield className="h-4 w-4 text-blue-600" />
            <span>Retell AI & Platform Status</span>
          </div>
          <dl className="grid grid-cols-2 gap-3 text-xs pt-2">
            <div>
              <dt className="text-slate-500">Retell API Key</dt>
              <dd className="font-medium text-slate-900">
                {retellStatus?.configured ? "Configured (Server-side)" : "Not Configured"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Agent ID</dt>
              <dd className="font-medium text-slate-900">
                {retellStatus?.agent_id_set ? "Configured" : "Not Set"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Outbound Number</dt>
              <dd className="font-medium text-slate-900">
                {retellStatus?.from_number_set ? "Configured" : "Not Set"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Media Retention Policy</dt>
              <dd className="font-medium text-slate-900">
                {retellStatus?.data_retention_days ?? 90} days
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Database Readiness</dt>
              <dd className="mt-0.5">
                <StatusBadge status={readiness?.database ?? "not_checked"} />
              </dd>
            </div>
          </dl>
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">
            Operator Media Access Key
          </h2>
          <p className="text-xs text-slate-500">
            Used only in memory for authorized transcript and recording playback requests.
          </p>
          <input
            type="password"
            value={keyInput}
            onChange={(e) => {
              setKeyInput(e.target.value);
              setSaved(false);
            }}
            placeholder="ADMIN_API_KEY"
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          />
          <button
            type="button"
            onClick={() => {
              onSaveAdminKey(keyInput.trim());
              setSaved(true);
            }}
            className="rounded-lg bg-[#0B1736] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            Save Session Key
          </button>
          {saved && (
            <p className="text-xs text-emerald-700">
              Admin media key updated for current session.
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}
