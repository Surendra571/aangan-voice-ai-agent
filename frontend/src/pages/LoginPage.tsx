import { ShieldCheck, Lock } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Card } from "../components/ui";

export function LoginPage({
  onLogin,
}: {
  onLogin: (operatorName: string, adminKey: string) => void;
}) {
  const [operatorName, setOperatorName] = useState("Operations Lead");
  const [adminKey, setAdminKey] = useState("");
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (operatorName.trim().length < 2) {
      setError("Please enter your operator name.");
      return;
    }
    setError(null);
    onLogin(operatorName.trim(), adminKey.trim());
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0B1736] px-4">
      <Card className="w-full max-w-md border-slate-200 p-8 shadow-lg">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-600 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-900">
              Aangan Voice AI
            </h1>
            <p className="text-xs text-slate-500">
              Aangan Capital Operations Console
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Operator Name
            </label>
            <input
              type="text"
              value={operatorName}
              onChange={(e) => setOperatorName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
              placeholder="e.g. Ananya Rao"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">
              Admin Media Access Key{" "}
              <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <div className="relative mt-1">
              <Lock className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
              <input
                type="password"
                value={adminKey}
                onChange={(e) => setAdminKey(e.target.value)}
                className="w-full rounded-lg border border-slate-300 py-2 pr-3 pl-9 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                placeholder="Required for transcript & recording playback"
              />
            </div>
          </div>

          {error && (
            <p className="text-xs font-medium text-rose-600">{error}</p>
          )}

          <button
            type="submit"
            className="w-full rounded-lg bg-[#0B1736] py-2.5 text-sm font-medium text-white hover:bg-slate-800"
          >
            Sign In to Operations Console
          </button>
        </form>
      </Card>
    </div>
  );
}
