import {
  Activity,
  ArrowRightLeft,
  BarChart3,
  Bot,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Menu,
  PhoneCall,
  Radio,
  Settings,
  ShieldCheck,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { useRouter } from "../router";
import type { HealthStatus } from "../types/api";

interface NavItem {
  label: string;
  to: string;
  icon: ReactNode;
}

const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Operations",
    items: [
      { label: "Dashboard Overview", to: "/", icon: <LayoutDashboard className="h-4 w-4" /> },
      { label: "Live Call Monitoring", to: "/calls/live", icon: <Radio className="h-4 w-4" /> },
      { label: "Call Management", to: "/calls", icon: <PhoneCall className="h-4 w-4" /> },
      { label: "Customers", to: "/customers", icon: <Users className="h-4 w-4" /> },
    ],
  },
  {
    title: "Underwriting & Leads",
    items: [
      { label: "Eligibility Applications", to: "/eligibility", icon: <ClipboardList className="h-4 w-4" /> },
      { label: "Qualified Leads", to: "/leads/qualified", icon: <CheckCircle2 className="h-4 w-4" /> },
      { label: "Disqualified Leads", to: "/leads/disqualified", icon: <XCircle className="h-4 w-4" /> },
      { label: "Loan Transfer Referrals", to: "/leads/loan-transfer", icon: <ArrowRightLeft className="h-4 w-4" /> },
      { label: "Callback Management", to: "/callbacks", icon: <CalendarClock className="h-4 w-4" /> },
    ],
  },
  {
    title: "Platform",
    items: [
      { label: "Voice Agent Config", to: "/agent-config", icon: <Bot className="h-4 w-4" /> },
      { label: "Analytics & Reporting", to: "/analytics", icon: <BarChart3 className="h-4 w-4" /> },
      { label: "Settings & Integrations", to: "/settings", icon: <Settings className="h-4 w-4" /> },
    ],
  },
];

export function Layout({
  children,
  health,
  operatorName,
  onLogout,
}: {
  children: ReactNode;
  health: HealthStatus | null;
  operatorName: string;
  onLogout: () => void;
}) {
  const { path, navigate } = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0B1736] text-slate-200">
      <div className="flex items-center gap-3 border-b border-white/10 px-5 py-4">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <div className="text-sm font-semibold tracking-tight text-white">
            Aangan Voice AI
          </div>
          <div className="text-[11px] text-slate-400">Aangan Capital Ops</div>
        </div>
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.title}>
            <div className="px-3 pb-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
              {group.title}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active =
                  item.to === "/"
                    ? path === "/"
                    : path === item.to ||
                      (item.to !== "/calls" && path.startsWith(item.to + "/"));
                return (
                  <button
                    key={item.to}
                    type="button"
                    onClick={() => {
                      navigate(item.to);
                      setMobileOpen(false);
                    }}
                    className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium transition-colors ${
                      active
                        ? "bg-blue-600 text-white"
                        : "text-slate-300 hover:bg-white/10 hover:text-white"
                    }`}
                  >
                    {item.icon}
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-white/10 p-4">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-xs font-medium text-white">{operatorName}</div>
            <div className="text-[11px] text-slate-400">Operations Lead</div>
          </div>
          <button
            type="button"
            onClick={onLogout}
            title="Sign out"
            className="rounded-md p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64">{sidebarContent}</div>
          <button
            type="button"
            aria-label="Close navigation"
            className="flex-1 bg-slate-900/50"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <span className="text-xs font-medium text-slate-500">
              Loan Against Property (LAP) Qualification Platform
            </span>
          </div>

          <div className="flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs">
            <Activity
              className={`h-3.5 w-3.5 ${
                health?.status === "ok" ? "text-emerald-600" : "text-amber-600"
              }`}
            />
            <span className="font-medium text-slate-700">
              {health ? `API: ${health.status} (${health.environment})` : "API: Checking..."}
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 lg:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
