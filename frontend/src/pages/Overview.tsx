import {
  ArrowDownRight,
  ArrowUpRight,
  BriefcaseBusiness,
  CircleDollarSign,
  ShieldCheck,
  Users
} from "lucide-react";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  PieChart,
  Pie,
  Cell
} from "recharts";
import { useEffect, useState } from "react";
import { getClients, getDashboard } from "../lib/api";

import MetricCard from "../components/MetricCard";
import Panel from "../components/Panel";
import Badge from "../components/Badge";
import DataTable from "../components/DataTable";


export default function Overview() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [clientRows, setClientRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getDashboard(), getClients(0, 50)])
      .then(([summary, clientsResponse]) => {
        setDashboard(summary);
        setClientRows(clientsResponse.items ?? []);
      })
      .catch((reason: any) => {
        setError(reason?.response?.data?.detail ?? "Unable to reach the backend.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <Panel title="Loading portfolio overview"><Empty text="Loading live backend data..." /></Panel>;
  }

  function Empty({ text }: { text: string }) {
    return (
      <div className="empty-state">
        <strong>{text}</strong>
      </div>
    );
  }

  if (error) {
    return <Panel title="Backend unavailable"><Empty text={error} /></Panel>;
  }

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">
            MONITORING OVERVIEW
          </div>

          <h1>Portfolio overview</h1>

          <p>
            Monitor portfolio health, client accounts and system activity.
          </p>
        </div>

        <div className="heading-actions">
          <Badge tone="blue">SYNTHETIC / LIVE API</Badge>

          <button className="button button-secondary">
            Last 12 months <span>⌄</span>
          </button>
        </div>
      </div>

      <div className="notice-bar">
        <span className="notice-mark">i</span>

        <span>
          Synthetic simulation values are backend-derived and are not historical performance.
        </span>
      </div>

      <div className="metric-grid">
        <MetricCard
          label="Assets under management"
          value={
            Object.entries(dashboard?.initial_capital_by_currency ?? {})
              .map(([currency, value]) => `${currency} ${value}`)
              .join(" · ") || "-"
          }
          detail="Initial capital by currency"
          icon={CircleDollarSign}
          tone="blue"
        />

        <MetricCard
          label="Client accounts"
          value={String(dashboard?.total_clients ?? clientRows.length)}
          detail="Backend client accounts"
          icon={Users}
          tone="violet"
        />

        <MetricCard
          label="Active portfolios"
          value={String(dashboard?.active_clients ?? "-")}
          detail="Active client accounts"
          icon={BriefcaseBusiness}
          tone="green"
        />

        <MetricCard
          label="Compliance status"
          value="Monitored"
          detail="Deterministic policy gate"
          icon={ShieldCheck}
          tone="amber"
        />
      </div>

      <div className="content-grid content-grid-main">
        <Panel
          title="Portfolio performance"
          subtitle="Backend monthly performance · synthetic data"
          action={
            <button className="text-button">
              View report →
            </button>
          }
        >
          <div className="chart-legend">
            <span>
              <i className="legend-blue" /> Portfolio
            </span>

            <span>
              <i className="legend-gray" /> Benchmark
            </span>
          </div>

          <div className="chart-area">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={[]}
                margin={{
                  top: 12,
                  right: 8,
                  left: -18,
                  bottom: 0
                }}
              >
                <defs>
                  <linearGradient
                    id="portfolioFill"
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop
                      offset="0%"
                      stopColor="#4568d8"
                      stopOpacity={0.18}
                    />

                    <stop
                      offset="95%"
                      stopColor="#4568d8"
                      stopOpacity={0}
                    />
                  </linearGradient>
                </defs>

                <CartesianGrid
                  stroke="#edf0f5"
                  vertical={false}
                />

                <XAxis
                  dataKey="month"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#8b95a7", fontSize: 11 }}
                />

                <YAxis
                  domain={[98, 122]}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#8b95a7", fontSize: 11 }}
                />

                <Tooltip
                  contentStyle={{
                    border: "1px solid #e8ebf1",
                    borderRadius: 10,
                    fontSize: 12
                  }}
                />

                <Area
                  type="monotone"
                  dataKey="portfolio"
                  stroke="#4568d8"
                  strokeWidth={2.5}
                  fill="url(#portfolioFill)"
                />

                <Area
                  type="monotone"
                  dataKey="benchmark"
                  stroke="#aab3c2"
                  strokeWidth={2}
                  strokeDasharray="5 4"
                  fill="transparent"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Asset allocation"
          subtitle="Illustrative model allocation"
        >
          <div className="allocation-chart">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={[]}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={62}
                  outerRadius={86}
                  paddingAngle={3}
                  stroke="none"
                >
                  {[].map((item: any) => (
                    <Cell
                      key={item.name}
                      fill={item.color}
                    />
                  ))}
                </Pie>

                <Tooltip formatter={(value) => `${value}%`} />
              </PieChart>
            </ResponsiveContainer>

            <div className="donut-center">
              <strong>100%</strong>
              <span>Allocated</span>
            </div>
          </div>

          <div className="allocation-legend">
            {[].map((item: any) => (
              <div key={item.name}>
                <span>
                  <i style={{ background: item.color }} />
                  {item.name}
                </span>

                <strong>{item.value}%</strong>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <div className="content-grid content-grid-bottom">
        <Panel
          title="Client accounts"
          subtitle="Selected sample client records"
          action={
            <a className="text-button" href="/clients">
              View all →
            </a>
          }
        >
          <DataTable
            rows={clientRows.slice(0, 4).map((client) => ({
              id: String(client.id),
              name: client.name,
              initials: client.name
                .split(" ")
                .map((part: string) => part[0])
                .join("")
                .slice(0, 2),
              profile: "Mandate-based",
              capital: `${client.currency} ${client.initial_capital}`,
              status: client.account_status === "active" ? "Healthy" : "Attention"
            }))}
            rowKey="id"
            columns={[
              {
                key: "name",
                title: "CLIENT",
                render: (row) => (
                  <div className="client-cell">
                    <span className="avatar">
                      {row.initials}
                    </span>

                    <div>
                      <strong>{row.name}</strong>
                      <small>{row.id}</small>
                    </div>
                  </div>
                )
              },
              {
                key: "profile",
                title: "RISK PROFILE"
              },
              {
                key: "capital",
                title: "CAPITAL",
                render: (row) => <strong>{row.capital}</strong>
              },
              {
                key: "status",
                title: "STATUS",
                render: (row) => (
                  <Badge
                    tone={
                      row.status === "Attention"
                        ? "amber"
                        : "green"
                    }
                  >
                    {row.status}
                  </Badge>
                )
              }
            ]}
          />
        </Panel>

        <Panel
          title="System activity"
          subtitle="Illustrative recent activity"
          action={
            <button className="text-button">
              Activity log →
            </button>
          }
        >
          <div className="activity-list">
            {[].map((activity: any) => (
              <div
                className="activity-item"
                key={activity.title}
              >
                <span className={`activity-icon ${activity.tone}`}>
                  <span />
                </span>

                <div className="activity-copy">
                  <strong>{activity.title}</strong>
                  <span>{activity.description}</span>
                </div>

                <time>{activity.time}</time>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <Panel
        title="Largest sample holdings"
        subtitle="Backend holdings data · select a client to view positions"
        action={
          <a className="text-button" href="/portfolios">
            All holdings →
          </a>
        }
      >
        <DataTable
          rows={[] as any[]}
          rowKey="symbol"
          columns={[
            {
              key: "symbol",
              title: "SYMBOL",
              render: (row: any) => (
                <strong className="symbol">{row.symbol}</strong>
              )
            },
            { key: "name", title: "ASSET" },
            { key: "type", title: "CLASS" },
            { key: "weight", title: "WEIGHT" },
            {
              key: "value",
              title: "MARKET VALUE",
              render: (row: any) => <strong>{row.value}</strong>
            },
            {
              key: "change",
              title: "DAY CHANGE",
              render: (row: any) => (
                <span
                  className={
                    row.change.startsWith("+")
                      ? "positive"
                      : "negative"
                  }
                >
                  {row.change.startsWith("+")
                    ? <ArrowUpRight size={13} />
                    : <ArrowDownRight size={13} />}

                  {row.change}
                </span>
              )
            }
          ]}
        />
      </Panel>
    </>
  );
}