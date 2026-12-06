
import { useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import Sidebar from "./components/Sidebar";
import Topbar from "./components/Topbar";

import Overview from "./pages/Overview";
import GenericPage from "./pages/GenericPage";

const pageConfig: Record<
  string,
  { title: string; section: string; description: string }
> = {
  "/clients": {
    title: "Client Management",
    section: "Clients",
    description: "Manage client accounts, mandates and investment profiles."
  },
  "/portfolios": {
    title: "Portfolio Management",
    section: "Portfolios",
    description: "Monitor asset allocation and portfolio holdings."
  },
  "/agents": {
    title: "Agent Intelligence",
    section: "Agents",
    description: "Monitor autonomous agents and execution states."
  },
  "/trades": {
    title: "Trade Management",
    section: "Trades",
    description: "Review simulated orders and execution activity."
  },
  "/risk": {
    title: "Risk & Compliance",
    section: "Risk",
    description: "Monitor risk limits and compliance controls."
  },
  "/market": {
    title: "Market Intelligence",
    section: "Market",
    description: "Explore market information and eligible assets."
  },
  "/simulation": {
    title: "Simulation Center",
    section: "Simulation",
    description: "Configure and monitor portfolio simulations."
  },
  "/observability": {
    title: "System Observability",
    section: "Observability",
    description: "Inspect system health and agent performance."
  },
  "/audit": {
    title: "Audit & Reports",
    section: "Audit",
    description: "Review decisions and execution history."
  },
  "/settings": {
    title: "Settings",
    section: "Settings",
    description: "Manage application configuration and integrations."
  }
};

export default function App() {
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();

  const currentPath = location.pathname;
  const currentPage = pageConfig[currentPath];

  const title = currentPath === "/"
    ? "Overview"
    : currentPage?.title ?? "PortfolioMind AI";

  const section = currentPath === "/"
    ? "Overview"
    : currentPage?.section ?? "Workspace";

  return (
    <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed((prev) => !prev)}
      />

      <main className="main-shell">
        <Topbar title={title} section={section} />

        <div className="main-content">
          <Routes>
            <Route path="/" element={<Overview />} />

            {Object.entries(pageConfig).map(([path, page]) => (
              <Route
                key={path}
                path={path}
                element={
                  <GenericPage
                    title={page.title}
                    description={page.description}
                    kind={path.slice(1)}
                  />
                }
              />
            ))}

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}
