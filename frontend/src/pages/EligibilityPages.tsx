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
import { useRouter } from "../router";
import type { EligibilityApplication, EligibilityStatus } from "../types/api";

export function EligibilityListPage({
  title,
  subtitle,
  fixedStatus,
}: {
  title: string;
  subtitle: string;
  fixedStatus?: EligibilityStatus;
}) {
  const { navigate } = useRouter();
  const [apps, setApps] = useState<EligibilityApplication[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>(fixedStatus ?? "");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setStatusFilter(fixedStatus ?? "");
  }, [fixedStatus]);

  const loadApps = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const activeStatus = fixedStatus ?? (statusFilter as EligibilityStatus | "");
      const resp = await apiClient.listEligibility({
        limit: 50,
        eligibility_status: activeStatus || undefined,
      });
      setApps(resp.data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load applications.",
      );
    } finally {
      setLoading(false);
    }
  }, [fixedStatus, statusFilter]);

  useEffect(() => {
    void loadApps();
  }, [loadApps]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
          <p className="text-xs text-slate-500">{subtitle}</p>
        </div>
        {!fixedStatus && (
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="">All Statuses</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="QUALIFIED">Qualified</option>
            <option value="DISQUALIFIED">Disqualified</option>
            <option value="LOAN_TRANSFER">Loan Transfer</option>
            <option value="PENDING_INFORMATION">Pending Info</option>
          </select>
        )}
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadApps} />
      ) : apps.length === 0 ? (
        <EmptyState
          title="No matching applications"
          description="Applications matching this criteria will appear here as calls progress."
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-3">Application</th>
                <th className="px-4 py-3">Property</th>
                <th className="px-4 py-3">Requested Loan</th>
                <th className="px-4 py-3">Market Value</th>
                <th className="px-4 py-3">Tenure</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Updated</th>
                <th className="px-4 py-3 text-right">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {apps.map((app) => (
                <tr key={app.id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 font-mono text-slate-700">
                    {app.id.slice(0, 8)}…
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {app.property_type} ({app.ownership_status})
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {formatINR(app.requested_loan_amount)}
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {formatINR(app.estimated_market_value)}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {app.requested_tenure_years !== null
                      ? `${app.requested_tenure_years} yrs`
                      : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={app.eligibility_status} />
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {formatDateTime(app.updated_at)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => navigate(`/eligibility/${app.id}`)}
                      className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-blue-600 hover:bg-blue-50"
                    >
                      View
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

export function EligibilityDetailPage({
  applicationId,
}: {
  applicationId: string;
}) {
  const [app, setApp] = useState<EligibilityApplication | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.getEligibilityById(applicationId);
      setApp(resp.data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load application.",
      );
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  if (loading) return <LoadingState />;
  if (error || !app) {
    return (
      <ErrorState
        message={error ?? "Application not found"}
        onRetry={loadDetail}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Eligibility Application Detail
          </h1>
          <p className="text-xs text-slate-500">
            Application {app.id} · Conversation {app.conversation_id}
          </p>
        </div>
        <StatusBadge status={app.eligibility_status} />
      </div>

      {app.disqualification_reason && (
        <Card className="border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-900">
          <strong>Disqualification Reason:</strong> {app.disqualification_reason}
        </Card>
      )}

      <Card className="p-6">
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          <div>
            <dt className="text-slate-500">Property Type</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {app.property_type}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Ownership Status</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {app.ownership_status}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Original Documents</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {app.original_documents_available === null
                ? "Not provided"
                : app.original_documents_available
                  ? "Available"
                  : "Not Available"}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Requested Loan Amount</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {formatINR(app.requested_loan_amount)}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Occupation</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {app.occupation}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Income Mode</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {app.income_mode}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Estimated Market Value</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {formatINR(app.estimated_market_value)}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Requested Tenure</dt>
            <dd className="mt-1 font-semibold text-slate-900">
              {app.requested_tenure_years !== null
                ? `${app.requested_tenure_years} years`
                : "—"}
            </dd>
          </div>
        </dl>
      </Card>
    </div>
  );
}
