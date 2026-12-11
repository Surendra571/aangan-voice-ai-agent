import {
  CheckCircle2,
  PhoneOutgoing,
  Plus,
  Search,
  UserPlus,
  X,
  AlertTriangle,
} from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { ApiError, apiClient } from "../api/client";
import { useRouter } from "../router";
import type { Customer, Language, RetellStatus } from "../types/api";

interface OutboundCallModalProps {
  open: boolean;
  onClose: () => void;
  onCallInitiated?: () => void;
}

export function OutboundCallModal({
  open,
  onClose,
  onCallInitiated,
}: OutboundCallModalProps) {
  const { navigate } = useRouter();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [retellStatus, setRetellStatus] = useState<RetellStatus | null>(null);
  const [loading, setLoading] = useState(true);

  const [mode, setMode] = useState<"existing" | "new">("existing");
  const [search, setSearch] = useState("");
  const [selectedCustomerId, setSelectedCustomerId] = useState("");
  const [language, setLanguage] = useState<Language>("en");

  const [newName, setNewName] = useState("");
  const [newPhone, setNewPhone] = useState("");

  const [calling, setCalling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successCall, setSuccessCall] = useState<{
    call_record_id: string;
    retell_call_id: string;
    customer_name: string;
  } | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setSuccessCall(null);
    setLoading(true);
    Promise.all([
      apiClient.listCustomers({ limit: 100 }),
      apiClient.getRetellStatus(),
    ])
      .then(([custResp, stResp]) => {
        setCustomers(custResp.data);
        setRetellStatus(stResp.data);
        if (custResp.data.length > 0 && !selectedCustomerId) {
          setSelectedCustomerId(custResp.data[0].id);
          setLanguage(custResp.data[0].preferred_language);
        }
      })
      .catch((err) => {
        setError(
          err instanceof Error ? err.message : "Failed to load customers.",
        );
      })
      .finally(() => setLoading(false));
  }, [open]);

  const filteredCustomers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return customers;
    return customers.filter(
      (c) =>
        c.customer_name.toLowerCase().includes(q) ||
        c.phone_number_masked.toLowerCase().includes(q),
    );
  }, [customers, search]);

  if (!open) return null;

  const handleSelectCustomer = (cust: Customer) => {
    setSelectedCustomerId(cust.id);
    setLanguage(cust.preferred_language);
  };

  const handleStartCall = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessCall(null);
    setCalling(true);

    try {
      let targetCustomerId = selectedCustomerId;
      let targetCustomerName =
        customers.find((c) => c.id === selectedCustomerId)?.customer_name ??
        "Customer";

      if (mode === "new") {
        if (!newName.trim() || !newPhone.trim()) {
          setError("Please enter customer name and E.164 phone number.");
          setCalling(false);
          return;
        }
        const created = await apiClient.createCustomer({
          customer_name: newName.trim(),
          phone_number: newPhone.trim(),
          preferred_language: language,
        });
        targetCustomerId = created.data.id;
        targetCustomerName = created.data.customer_name;
      } else if (!targetCustomerId) {
        setError("Please select a customer to call.");
        setCalling(false);
        return;
      }

      const resp = await apiClient.initiateOutboundCall(
        targetCustomerId,
        language,
      );
      setSuccessCall({
        call_record_id: resp.data.call_record_id,
        retell_call_id: resp.data.retell_call_id,
        customer_name: targetCustomerName,
      });
      onCallInitiated?.();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to initiate outbound call.",
      );
    } finally {
      setCalling(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
              <PhoneOutgoing className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Voice Agent Outbound Call
              </h2>
              <p className="text-xs text-slate-500">
                Trigger an AI LAP qualification call via Retell AI
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleStartCall} className="space-y-4 p-5">
          {retellStatus && !retellStatus.configured && (
            <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <div>
                <p className="font-medium">Retell AI is not fully configured</p>
                <p className="mt-0.5 text-amber-700">
                  Check server <code>.env</code> for Retell credentials (
                  {!retellStatus.agent_id_set ? "RETELL_AGENT_ID missing; " : ""}
                  {!retellStatus.from_number_set ? "RETELL_FROM_NUMBER missing; " : ""}
                  RETELL_API_KEY).
                </p>
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
              {error}
            </div>
          )}

          {successCall && (
            <div className="space-y-2.5 rounded-lg border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-800">
              <div className="flex items-center gap-2 font-semibold">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Outbound Call Initiated for {successCall.customer_name}
              </div>
              <p className="font-mono text-[11px] text-emerald-700">
                Retell Call ID: {successCall.retell_call_id}
              </p>
              <div className="flex gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    navigate(`/calls/${successCall.call_record_id}`);
                  }}
                  className="rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
                >
                  View Call Detail
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    navigate("/live-calls");
                  }}
                  className="rounded-md border border-emerald-300 bg-white px-3 py-1.5 text-xs font-medium text-emerald-800 hover:bg-emerald-100"
                >
                  Live Monitor
                </button>
              </div>
            </div>
          )}

          {/* Mode Toggle */}
          <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => setMode("existing")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 transition ${
                mode === "existing"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Search className="h-3.5 w-3.5" />
              Existing Customer
            </button>
            <button
              type="button"
              onClick={() => setMode("new")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 transition ${
                mode === "new"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <UserPlus className="h-3.5 w-3.5" />
              New Customer
            </button>
          </div>

          {mode === "existing" ? (
            <div className="space-y-2">
              <label className="block text-xs font-medium text-slate-700">
                Select Customer
              </label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search by name or phone..."
                  className="w-full rounded-lg border border-slate-300 py-2 pl-8 pr-3 text-xs focus:border-blue-500 focus:outline-none"
                />
              </div>
              <div className="max-h-44 overflow-y-auto rounded-lg border border-slate-200 divide-y divide-slate-100">
                {loading ? (
                  <div className="p-3 text-center text-xs text-slate-500">
                    Loading customers...
                  </div>
                ) : filteredCustomers.length === 0 ? (
                  <div className="p-3 text-center text-xs text-slate-500">
                    No matching customers found. Switch to "New Customer" to add one.
                  </div>
                ) : (
                  filteredCustomers.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => handleSelectCustomer(c)}
                      className={`flex w-full items-center justify-between px-3 py-2.5 text-left text-xs transition ${
                        selectedCustomerId === c.id
                          ? "bg-blue-50 text-blue-900"
                          : "hover:bg-slate-50"
                      }`}
                    >
                      <div>
                        <p className="font-medium text-slate-900">
                          {c.customer_name}
                        </p>
                        <p className="font-mono text-[11px] text-slate-500">
                          {c.phone_number_masked}
                        </p>
                      </div>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium uppercase text-slate-600">
                        {c.preferred_language}
                      </span>
                    </button>
                  ))
                )}
              </div>
            </div>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Customer Name
                </label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Rajesh Sharma"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Phone Number (E.164)
                </label>
                <input
                  type="text"
                  required
                  value={newPhone}
                  onChange={(e) => setNewPhone(e.target.value)}
                  placeholder="+919876543210"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
                />
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700">
              Conversation Language
            </label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value as Language)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
            >
              <option value="en">English (en)</option>
              <option value="hi">Hindi (hi)</option>
            </select>
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={calling}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#0B1736] px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {mode === "new" ? (
                <Plus className="h-3.5 w-3.5" />
              ) : (
                <PhoneOutgoing className="h-3.5 w-3.5" />
              )}
              {calling ? "Initiating Call..." : "Start Voice Agent Call"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
