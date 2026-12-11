import { PhoneOutgoing, Plus, Search, User } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, apiClient } from "../api/client";
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  formatDateTime,
} from "../components/ui";
import { useRouter } from "../router";
import type { Conversation, Customer, Language } from "../types/api";

export function CustomerManagementPage() {
  const { navigate } = useRouter();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [langFilter, setLangFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [lang, setLang] = useState<Language>("en");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const loadCustomers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.listCustomers({
        limit: 50,
        search: search.trim() || undefined,
        preferred_language: langFilter || undefined,
      });
      setCustomers(resp.data);
      setTotal(resp.meta.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load customers.");
    } finally {
      setLoading(false);
    }
  }, [search, langFilter]);

  useEffect(() => {
    void loadCustomers();
  }, [loadCustomers]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      await apiClient.createCustomer({
        customer_name: name,
        phone_number: phone,
        preferred_language: lang,
      });
      setName("");
      setPhone("");
      setShowCreate(false);
      await loadCustomers();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create customer.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOutboundCall = async (customer: Customer) => {
    setActionMsg(null);
    try {
      const resp = await apiClient.initiateOutboundCall(
        customer.id,
        customer.preferred_language,
      );
      setActionMsg(`Outbound call initiated (${resp.data.retell_call_id}).`);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Unable to initiate outbound call.";
      setActionMsg(`Call not initiated: ${msg}`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Customer Management
          </h1>
          <p className="text-xs text-slate-500">
            {total} registered customers · Phone numbers masked for PII protection
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#0B1736] px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
        >
          <Plus className="h-3.5 w-3.5" />
          Add Customer
        </button>
      </div>

      {actionMsg && (
        <div className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs text-blue-800">
          {actionMsg}
        </div>
      )}

      {showCreate && (
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">
            Register Existing Customer
          </h2>
          <form
            onSubmit={handleCreate}
            className="mt-4 grid gap-4 sm:grid-cols-3"
          >
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Customer Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                minLength={2}
                placeholder="e.g. Rohan Mehta"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Phone Number (E.164)
              </label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
                placeholder="+9198XXXXXXXX"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Preferred Language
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
            {formError && (
              <p className="text-xs font-medium text-rose-600 sm:col-span-3">
                {formError}
              </p>
            )}
            <div className="flex gap-2 sm:col-span-3">
              <button
                type="submit"
                disabled={submitting}
                className="rounded-lg bg-blue-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {submitting ? "Saving..." : "Save Customer"}
              </button>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded-lg border border-slate-300 px-4 py-1.5 text-xs font-medium text-slate-700"
              >
                Cancel
              </button>
            </div>
          </form>
        </Card>
      )}

      <Card className="flex flex-wrap items-center gap-3 p-4">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by customer name..."
            className="w-full rounded-lg border border-slate-200 py-1.5 pr-3 pl-9 text-sm focus:border-blue-600 focus:outline-none"
          />
        </div>
        <select
          value={langFilter}
          onChange={(e) => setLangFilter(e.target.value)}
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm"
        >
          <option value="">All Languages</option>
          <option value="en">English</option>
          <option value="hi">Hindi</option>
        </select>
      </Card>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadCustomers} />
      ) : customers.length === 0 ? (
        <EmptyState
          title="No customers found"
          description="Add a customer or adjust your search filters."
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Phone (Masked)</th>
                <th className="px-4 py-3">Language</th>
                <th className="px-4 py-3">Verification</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {customers.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 font-medium text-slate-900">
                    <button
                      type="button"
                      onClick={() => navigate(`/customers/${c.id}`)}
                      className="hover:text-blue-600 hover:underline"
                    >
                      {c.customer_name}
                    </button>
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-600">
                    {c.phone_number_masked}
                  </td>
                  <td className="px-4 py-3 uppercase text-slate-600">
                    {c.preferred_language}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={c.identity_verification_status} />
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {formatDateTime(c.created_at)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => navigate(`/customers/${c.id}`)}
                        className="rounded-md border border-slate-200 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-100"
                      >
                        Profile
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleOutboundCall(c)}
                        className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-blue-700"
                      >
                        <PhoneOutgoing className="h-3 w-3" />
                        Call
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

export function CustomerProfilePage({ customerId }: { customerId: string }) {
  const { navigate } = useRouter();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [custResp, convResp] = await Promise.all([
        apiClient.getCustomer(customerId),
        apiClient.listConversations({ customer_id: customerId, limit: 20 }),
      ]);
      setCustomer(custResp.data);
      setConversations(convResp.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load customer.");
    } finally {
      setLoading(false);
    }
  }, [customerId]);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  if (loading) return <LoadingState message="Loading customer profile..." />;
  if (error || !customer) {
    return <ErrorState message={error ?? "Customer not found"} onRetry={loadProfile} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-200 text-slate-700">
            <User className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-slate-900">
              {customer.customer_name}
            </h1>
            <p className="text-xs text-slate-500">
              {customer.phone_number_masked} · Preferred Language:{" "}
              {customer.preferred_language.toUpperCase()}
            </p>
          </div>
        </div>
        <StatusBadge status={customer.identity_verification_status} />
      </div>

      <Card className="p-5">
        <h2 className="text-sm font-semibold text-slate-900">
          Qualification Conversations
        </h2>
        {conversations.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500">
            No qualification conversations for this customer yet.
          </p>
        ) : (
          <div className="mt-3 divide-y divide-slate-100">
            {conversations.map((conv) => (
              <div
                key={conv.id}
                className="flex items-center justify-between py-3 text-xs"
              >
                <div>
                  <div className="font-medium text-slate-800">
                    Conversation {conv.id}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Started: {formatDateTime(conv.started_at)} · Current question:{" "}
                    {conv.current_question ?? "None"}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge status={conv.status} />
                  <button
                    type="button"
                    onClick={() => navigate(`/calls`)}
                    className="text-blue-600 hover:underline"
                  >
                    Calls
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
