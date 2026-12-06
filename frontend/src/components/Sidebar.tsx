
import { NavLink } from "react-router-dom";

import {
  ArrowLeftRight,
  BarChart3,
  BriefcaseBusiness,
  ChartNoAxesCombined,
  ChevronLeft,
  ChevronRight,
  FileClock,
  LayoutDashboard,
  LineChart,
  RadioTower,
  Settings2,
  ShieldCheck,
  Users,
  Workflow
} from "lucide-react";

type Props = {
  collapsed: boolean;
  onToggle: () => void;
};

const items = [
  { label: "Overview", path: "/", icon: LayoutDashboard },
  { label: "Clients", path: "/clients", icon: Users },
  { label: "Portfolios", path: "/portfolios", icon: BriefcaseBusiness },
  { label: "Agent Intelligence", path: "/agents", icon: Workflow },
  { label: "Trade Management", path: "/trades", icon: ArrowLeftRight },
  { label: "Risk & Compliance", path: "/risk", icon: ShieldCheck },
  { label: "Market Intelligence", path: "/market", icon: LineChart },
  { label: "Simulation Center", path: "/simulation", icon: ChartNoAxesCombined },
  { label: "System Observability", path: "/observability", icon: RadioTower },
  { label: "Audit & Reports", path: "/audit", icon: FileClock }
];

export default function Sidebar({ collapsed, onToggle }: Props) {
  return (
    <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
      <div className="brand">
        <div className="brand-mark">
          <BarChart3 size={21} />
        </div>

        <div className="brand-text">
          <strong>PortfolioMind</strong>
          <span>AI MANAGEMENT SUITE</span>
        </div>

        <button
          className="sidebar-toggle"
          onClick={onToggle}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!collapsed}
        >
          {collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}
        </button>
      </div>

      <div className="workspace-label">WORKSPACE</div>

      <nav className="nav-list">
        {items.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            title={collapsed ? label : undefined}
            aria-label={label}
            className={({ isActive }) =>
              `nav-link ${isActive ? "active" : ""}`
            }
          >
            <Icon size={18} strokeWidth={1.8} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <NavLink
          to="/settings"
          title={collapsed ? "Settings" : undefined}
          aria-label="Settings"
          className={({ isActive }) =>
            `nav-link ${isActive ? "active" : ""}`
          }
        >
          <Settings2 size={18} />
          <span>Settings</span>
        </NavLink>

        <div className="workspace-card">
          <div className="workspace-avatar">PM</div>
          <div>
            <strong>Demo workspace</strong>
            <span>Simulation environment</span>
          </div>
        </div>

        <div className="sidebar-foot">
          <span className="online-dot" />
          Simulation mode · No live trading
        </div>
      </div>
    </aside>
  );
}
