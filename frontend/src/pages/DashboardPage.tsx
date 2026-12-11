import {
  ArrowRightLeft,
  CalendarClock,
  CheckCircle2,
  PhoneCall,
  PhoneOutgoing,
  TrendingUp,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  Area,
  AreaChart,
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
import { OutboundCallModal } from "../components/OutboundCallModal";
import { useRouter } from "../router";
import type { AnalyticsOverview, Conversation } from "../types/api";

export function DashboardPage() {
  const { navigate } = useRouter();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [recentConvs, setRecentConvs] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCallModal, setShowCallModal] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ovResp, convResp] = await Promise.all([
        apiClient.getAnalyticsOverview(),
        apiClient.listConversations({ limit: 6 }),
      ]);
      setOverview(ovResp.data);
      setRecentConvs(convResp.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading) return <LoadingState message="Loading operations overview..." />;
  if (error || !overview) {
    return <ErrorState message={error ?? "Unable to load overview"} onRetry={loadData} />;
  }

  const completedCalls = overview.calls_by_status.COMPLETED ?? 0;
  const qualifiedLeads = overview.eligibility_by_status.QUALIFIED ?? 0;
  const disqualifiedLeads = overview.eligibility_by_status.DISQUALIFIED ?? 0;
  const loanTransfers = overview.eligibility_by_status.LOAN_TRANSFER ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Dashboard Overview
          </h1>
          <p className="text-xs text-slate-500">
            Real-time LAP qualification funnel, calling volume, and agent activity
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowCallModal(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0B1736] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <PhoneOutgoing className="h-3.5 w-3.5" />
            Call Customer (Voice Agent)
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Refresh Metrics
          </button>
        </div>
      </div>

      <OutboundCallModal
        open={showCallModal}
        onClose={() => setShowCallModal(false)}
        onCallInitiated={() => void loadData()}
      />

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Total Calls"
          value={overview.total_calls}
          subtext={`${completedCalls} completed calls`}
          icon={<PhoneCall className="h-4 w-4 text-blue-600" />}
        />
        <KpiCard
          label="Qualified Leads"
          value={qualifiedLeads}
          subtext={`${overview.qualification_conversion_rate}% conversion rate`}
          icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />}
        />
        <KpiCard
          label="Disqualified Leads"
          value={disqualifiedLeads}
          subtext={`${loanTransfers} loan transfer referrals`}
          icon={<XCircle className="h-4 w-4 text-rose-600" />}
        />
        <KpiCard
          label="Pending Callbacks"
          value={overview.pending_callbacks}
          subtext={`${overview.total_callback_requests} total callback requests`}
          icon={<CalendarClock className="h-4 w-4 text-amber-600" />}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard
          label="Completed Calls"
          value={completedCalls}
          icon={<PhoneCall className="h-4 w-4 text-emerald-600" />}
        />
        <KpiCard
          label="Loan Transfer Requests"
          value={loanTransfers}
          icon={<ArrowRightLeft className="h-4 w-4 text-amber-600" />}
        />
        <KpiCard
          label="Qualification Conversion"
          value={`${overview.qualification_conversion_rate}%`}
          subtext={
            overview.average_call_duration_seconds !== null
              ? `Avg duration: ${overview.average_call_duration_seconds}s`
              : "No duration data yet"
          }
          icon={<TrendingUp className="h-4 w-4 text-blue-600" />}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Daily Calling Activity
          </h2>
          <p className="text-xs text-slate-500">
            Total vs. completed calls over recent days
          </p>
          {overview.daily_calling_activity.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">
              No call activity recorded yet.
            </div>
          ) : (
            <div className="mt-4 h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={overview.daily_calling_activity}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#64748b" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
                  <Tooltip />
                  <Bar dataKey="total_calls" name="Total Calls" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="completed_calls" name="Completed" fill="#059669" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Call Duration Trends (Seconds)
          </h2>
          <p className="text-xs text-slate-500">
            Average call duration per day
          </p>
          {overview.daily_calling_activity.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">
              No call duration data recorded yet.
            </div>
          ) : (
            <div className="mt-4 h-60">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={overview.daily_calling_activity}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#64748b" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#64748b" }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="avg_duration_seconds"
                    name="Avg Duration (s)"
                    stroke="#0B1736"
                    fill="#dbeafe"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      {/* Recent Conversations & Latest Agent Activity */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">
              Recent Conversations
            </h2>
            <button
              type="button"
              onClick={() => navigate("/eligibility")}
              className="text-xs font-medium text-blue-600 hover:underline"
            >
              View all
            </button>
          </div>
          {recentConvs.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title="No conversations yet"
                description="Initiate an outbound call or create a conversation to see live qualification progress."
              />
            </div>
          ) : (
            <div className="mt-4 divide-y divide-slate-100">
              {recentConvs.map((conv) => (
                <div
                  key={conv.id}
                  className="flex items-center justify-between py-2.5 text-xs"
                >
                  <div>
                    <div className="font-medium text-slate-800">
                      {conv.id.slice(0, 8)}… ({conv.language.toUpperCase()})
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Next: {conv.current_question ?? "Completed / None"}
                    </div>
                  </div>
                  <StatusBadge status={conv.status} />
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Latest Agent Activity
          </h2>
          {overview.recent_activity.length === 0 ? (
            <div className="mt-4 text-xs text-slate-400">
              No audit events recorded yet.
            </div>
          ) : (
            <div className="mt-4 divide-y divide-slate-100">
              {overview.recent_activity.map((act) => (
                <div
                  key={act.id}
                  className="flex items-center justify-between py-2.5 text-xs"
                >
                  <div>
                    <div className="font-medium text-slate-800">
                      {act.event_type.replace(/_/g, " ")}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Actor: {act.actor} · Conv {act.conversation_id.slice(0, 8)}…
                    </div>
                  </div>
                  <span className="text-[11px] text-slate-400">
                    {formatDateTime(act.created_at)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
