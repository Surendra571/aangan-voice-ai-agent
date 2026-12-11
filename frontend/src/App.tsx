import { useEffect, useState } from "react";
import { apiClient } from "./api/client";
import { Layout } from "./components/Layout";
import {
  CallDetailPage,
  CallManagementPage,
  LiveCallMonitoringPage,
} from "./pages/CallsPages";
import {
  CustomerManagementPage,
  CustomerProfilePage,
} from "./pages/CustomersPages";
import { DashboardPage } from "./pages/DashboardPage";
import {
  EligibilityDetailPage,
  EligibilityListPage,
} from "./pages/EligibilityPages";
import { LoginPage } from "./pages/LoginPage";
import {
  AnalyticsReportingPage,
  CallbackManagementPage,
  SettingsIntegrationsPage,
  VoiceAgentConfigPage,
} from "./pages/OperationsPages";
import { RouterProvider, matchRoute, useRouter } from "./router";
import type { HealthStatus } from "./types/api";

function AppRoutes({
  health,
  operatorName,
  adminKey,
  onSaveAdminKey,
  onLogout,
}: {
  health: HealthStatus | null;
  operatorName: string;
  adminKey: string;
  onSaveAdminKey: (key: string) => void;
  onLogout: () => void;
}) {
  const { path } = useRouter();

  const renderPage = () => {
    if (path === "/") return <DashboardPage />;
    if (path === "/customers") return <CustomerManagementPage />;
    const custMatch = matchRoute("/customers/:id", path);
    if (custMatch) return <CustomerProfilePage customerId={custMatch.id} />;

    if (path === "/agent-config") return <VoiceAgentConfigPage />;
    if (path === "/calls") return <CallManagementPage />;
    if (path === "/calls/live") return <LiveCallMonitoringPage />;
    const callMatch = matchRoute("/calls/:id", path);
    if (callMatch) return <CallDetailPage callId={callMatch.id} adminKey={adminKey} />;

    if (path === "/eligibility") {
      return (
        <EligibilityListPage
          title="Eligibility Applications"
          subtitle="All LAP qualification applications across every stage"
        />
      );
    }
    const eligMatch = matchRoute("/eligibility/:id", path);
    if (eligMatch) return <EligibilityDetailPage applicationId={eligMatch.id} />;

    if (path === "/leads/qualified") {
      return (
        <EligibilityListPage
          title="Qualified Leads"
          subtitle="Verified customers eligible for senior loan expert referral"
          fixedStatus="QUALIFIED"
        />
      );
    }
    if (path === "/leads/disqualified") {
      return (
        <EligibilityListPage
          title="Disqualified Leads"
          subtitle="Applications disqualified by deterministic underwriting rules"
          fixedStatus="DISQUALIFIED"
        />
      );
    }
    if (path === "/leads/loan-transfer") {
      return (
        <EligibilityListPage
          title="Loan Transfer Referrals"
          subtitle="Customers with existing property loans routed to loan transfer specialists"
          fixedStatus="LOAN_TRANSFER"
        />
      );
    }
    if (path === "/callbacks") return <CallbackManagementPage />;
    if (path === "/analytics") return <AnalyticsReportingPage />;
    if (path === "/settings") {
      return (
        <SettingsIntegrationsPage
          adminKey={adminKey}
          onSaveAdminKey={onSaveAdminKey}
        />
      );
    }
    return <DashboardPage />;
  };

  return (
    <Layout health={health} operatorName={operatorName} onLogout={onLogout}>
      {renderPage()}
    </Layout>
  );
}

export function App() {
  const [authenticated, setAuthenticated] = useState(true);
  const [operatorName, setOperatorName] = useState("Operations Lead");
  const [adminKey, setAdminKey] = useState("");
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .getHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch(() => {
        if (active) setHealth(null);
      });
    return () => {
      active = false;
    };
  }, []);

  if (!authenticated || window.location.pathname === "/login") {
    return (
      <LoginPage
        onLogin={(name, key) => {
          setOperatorName(name);
          setAdminKey(key);
          setAuthenticated(true);
          if (window.location.pathname === "/login") {
            window.history.pushState({}, "", "/");
          }
        }}
      />
    );
  }

  return (
    <RouterProvider>
      <AppRoutes
        health={health}
        operatorName={operatorName}
        adminKey={adminKey}
        onSaveAdminKey={setAdminKey}
        onLogout={() => setAuthenticated(false)}
      />
    </RouterProvider>
  );
}

export default App;
