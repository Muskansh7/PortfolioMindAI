import { useEffect, useState } from "react";
import {
  getAssets,
  getAudit,
  getClients,
  getOrders,
  getPortfolio,
  getPerformance,
  getOptimization,
  getRisk,
  runWorkflow,
  getSimulations,
  createSimulation
} from "../lib/api";

import {
  Search,
  Download,
  Plus,
  SlidersHorizontal,
  ClipboardCheck
} from "lucide-react";

import Panel from "../components/Panel";
import Badge from "../components/Badge";
import DataTable from "../components/DataTable";


type Props = {
  title: string;
  description: string;
  kind: string;
};

const configs: Record<
  string,
  {
    columns: { key: string; title: string }[];
    rows: Record<string, string>[];
  }
> = {
  market: {
    columns: [
      { key: "symbol", title: "SYMBOL" },
      { key: "name", title: "ASSET" },
      { key: "type", title: "ASSET CLASS" },
      { key: "sector", title: "SECTOR" },
      { key: "currency", title: "CURRENCY" },
      { key: "status", title: "STATUS" }
    ],
    rows: []
  },
  clients: {
    columns: [
      { key: "id", title: "CLIENT ID" },
      { key: "name", title: "CLIENT NAME" },
      { key: "profile", title: "RISK PROFILE" },
      { key: "capital", title: "INVESTED CAPITAL" },
      { key: "status", title: "ACCOUNT STATUS" }
    ],
    rows: []
  },

  portfolios: {
    columns: [
      { key: "symbol", title: "SYMBOL" },
      { key: "name", title: "ASSET" },
      { key: "type", title: "ASSET CLASS" },
      { key: "weight", title: "WEIGHT" },
      { key: "value", title: "MARKET VALUE" },
      { key: "change", title: "DAY CHANGE" }
    ],
    rows: []
  },
  performance: {
    columns: [
      { key: "id", title: "MONTH" },
      { key: "name", title: "PERIOD" },
      { key: "profile", title: "DATA TYPE" },
      { key: "capital", title: "PORTFOLIO VALUE" },
      { key: "status", title: "COMPLIANCE" }
    ],
    rows: []
  },
  optimization: {
    columns: [
      { key: "id", title: "SYMBOL" },
      { key: "name", title: "ASSET CLASS" },
      { key: "profile", title: "TARGET WEIGHT" },
      { key: "capital", title: "EST. TRADE VALUE" },
      { key: "status", title: "STATUS" }
    ],
    rows: []
  },

  trades: {
    columns: [
      { key: "id", title: "ORDER ID" },
      { key: "client", title: "CLIENT" },
      { key: "side", title: "SIDE" },
      { key: "asset", title: "ASSET" },
      { key: "quantity", title: "QUANTITY" },
      { key: "status", title: "STATUS" }
    ],
    rows: []
  },

  audit: {
    columns: [
      { key: "event", title: "EVENT" },
      { key: "actor", title: "ACTOR" },
      { key: "entity", title: "ENTITY" },
      { key: "time", title: "TIMESTAMP" },
      { key: "status", title: "RESULT" }
    ],
    rows: []
  },
  compliance: {
    columns: [
      { key: "id", title: "DECISION ID" },
      { key: "name", title: "EVENT" },
      { key: "profile", title: "ACTOR" },
      { key: "capital", title: "ENTITY" },
      { key: "status", title: "RESULT" }
    ],
    rows: []
  }
};

export default function GenericPage({
  title,
  description,
  kind
}: Props) {
  const [query, setQuery] = useState("");
  const [liveRows, setLiveRows] = useState<Record<string, string>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [simulationName, setSimulationName] = useState("Baseline 24-month run");
  const [simulationResult, setSimulationResult] = useState<any>(null);
  const [simulationHistory, setSimulationHistory] = useState<any[]>([]);

  useEffect(() => {
    if (kind !== "simulation") return;
    getSimulations()
      .then((response: any) => setSimulationHistory(response.items ?? []))
      .catch((reason: any) => setError(reason?.response?.data?.detail ?? "Unable to load simulations."));
  }, [kind, simulationResult]);

  useEffect(() => {
    if (!["clients", "portfolios", "performance", "optimization", "risk", "compliance", "trades", "audit", "market", "agents", "observability"].includes(kind)) {
      return;
    }
    setLoading(true);
    setError("");
    const request =
      kind === "clients" ? getClients() :
      kind === "trades" ? getOrders() :
      kind === "audit" ? getAudit() :
      kind === "compliance" ? getAudit() :
      kind === "observability" ? getAudit() :
      kind === "risk" ? getClients().then(async (response: any) => {
        const clientId = response.items?.[0]?.id;
        return clientId ? getRisk(clientId) : { items: [] };
      }) :
      kind === "agents" ? getClients().then((response: any) => {
        const clientId = response.items?.[0]?.id;
        return clientId ? runWorkflow(clientId) : { explanations: [] };
      }) :
      ["portfolios", "performance", "optimization", "risk", "observability"].includes(kind)
        ? getClients().then(async (response: any) => {
            const clientId = response.items?.[0]?.id;
            if (!clientId) return { items: [] };
            if (kind === "portfolios") return getPortfolio(clientId);
            if (kind === "performance") return getPerformance(clientId);
            if (kind === "optimization") return getOptimization(clientId);
            if (kind === "risk") return getRisk(clientId);
            return { items: [] };
          })
        : getAssets();
    request
      .then((response: any) => {
        if (kind === "compliance") {
          setLiveRows((response.items ?? []).map((event: any) => ({
            id: String(event.id),
            name: event.event_type,
            profile: event.actor,
            capital: event.entity_type,
            status: event.details?.decision ?? "recorded"
          })));
        } else if (kind === "risk") {
          setLiveRows([{
            id: "risk",
            name: response.risk_profile ?? "Unknown",
            profile: response.compliant ? "Compliant" : "Review",
            capital: String(response.portfolio_value ?? "0"),
            status: response.reasons?.length ? "Attention" : "Healthy"
          }]);
        } else if (kind === "observability") {
          setLiveRows((response.items ?? []).map((event: any) => ({
            id: String(event.id),
            name: event.event_type,
            profile: event.actor,
            capital: event.entity_type,
            status: "recorded"
          })));
        } else if (kind === "agents") {
          setLiveRows((response.explanations ?? []).map((text: string, index: number) => ({
            event: `Agent step ${index + 1}`,
            actor: "Agent workflow",
            entity: "workflow",
            time: "Synthetic",
            status: text
          })));
        } else if (kind === "portfolios") {
          setLiveRows((response.holdings ?? []).map((holding: any) => ({
            symbol: holding.symbol,
            name: holding.name,
            type: holding.asset_class,
            weight: "—",
            value: String(holding.market_value),
            change: "—"
          })));
        } else if (kind === "performance") {
          setLiveRows((response.monthly ?? []).map((month: any) => ({
            id: String(month.month_number),
            name: `Month ${month.month_number}`,
            profile: "Synthetic",
            capital: String(month.portfolio_value),
            status: month.compliance_violations === 0 ? "Healthy" : "Attention"
          })));
        } else if (kind === "optimization") {
          setLiveRows((response.target_weights ?? []).map((target: any) => ({
            id: target.symbol,
            name: target.asset_class,
            profile: String(target.target_weight),
            capital: String(target.estimated_trade_value),
            status: "Recommended"
          })));
        } else if (kind === "risk") {
          setLiveRows([{
            id: "risk",
            name: response.risk_profile,
            profile: response.compliant ? "Compliant" : "Review",
            capital: String(response.portfolio_value),
            status: response.reasons?.length ? "Attention" : "Healthy"
          }]);
        } else if (kind === "clients") {
          setLiveRows((response.items ?? []).map((client: any) => ({
            id: String(client.id),
            name: client.name,
            profile: "Mandate-based",
            capital: `${client.currency} ${client.initial_capital}`,
            status: client.account_status
          })));
        } else if (kind === "trades") {
          setLiveRows((response.items ?? []).map((order: any) => ({
            id: String(order.id),
            client: String(order.client_id),
            side: order.side,
            asset: String(order.asset_id),
            quantity: String(order.quantity),
            status: order.status
          })));
        } else if (kind === "audit") {
          setLiveRows((response.items ?? []).map((event: any) => ({
            event: event.event_type,
            actor: event.actor,
            entity: event.entity_type,
            time: event.timestamp,
            status: event.details?.decision ?? "recorded"
          })));
        } else {
          setLiveRows((response.items ?? []).map((asset: any) => ({
            symbol: asset.symbol,
            name: asset.name,
            type: asset.asset_class,
            sector: asset.sector ?? "Unclassified",
            currency: asset.currency,
            status: asset.is_active ? "Active" : "Inactive"
          })));
        }
      })
      .catch((reason: any) =>
        setError(reason?.response?.data?.detail ?? "Unable to load backend data.")
      )
      .finally(() => setLoading(false));
  }, [kind]);

  if (kind === "agents") {
    return (
      <>
        <Heading title={title} description={description} />

        <div className="agent-grid">
          {[
            "Market Intelligence",
            "Portfolio Optimization",
            "Risk Management",
            "Compliance",
            "Execution"
          ].map((name) => (
            <div className="agent-card" key={name}>
              <div className="agent-card-top">
                <div className="agent-symbol">
                  {name.split(" ").map((x) => x[0]).join("").slice(0, 2)}
                </div>
                <Badge tone="green">Configured</Badge>
              </div>
              <h3>{name}</h3>
              <p>Deterministic specialist agent</p>
              <div className="agent-card-foot">
                <span>Execution mode</span>
                <strong>Synthetic</strong>
              </div>
            </div>
          ))}
        </div>

        <Panel
          title="Agent execution trace"
          subtitle="Live traces will be available after orchestration integration"
        >
          <Empty text="No agent executions recorded yet." />
        </Panel>
      </>
    );
  }

  if (kind === "simulation") {
    return (
      <>
        <Heading title={title} description={description} />

        <div className="metric-grid">
          <div className="metric-card">
            <div className="metric-top">Simulation horizon</div>
            <div className="metric-value">24 months</div>
            <div className="metric-detail">Target evaluation period</div>
          </div>

          <div className="metric-card">
            <div className="metric-top">Client universe</div>
            <div className="metric-value">50</div>
            <div className="metric-detail">Target accounts per run</div>
          </div>

          <div className="metric-card">
            <div className="metric-top">Simulation status</div>
            <div className="metric-value">Not started</div>
            <div className="metric-detail">Awaiting simulation engine</div>
          </div>
        </div>

        <Panel
          title="New simulation"
          subtitle="Configure a reproducible portfolio simulation"
        >
          <div className="form-grid">
            <label>
              Simulation name
              <input
                value={simulationName}
                onChange={(event) => setSimulationName(event.target.value)}
                placeholder="e.g. Baseline 24-month run"
              />
            </label>

            <label>
              Start date
              <input type="date" />
            </label>

            <label>
              Duration
              <select defaultValue="24">
                <option value="24">24 months</option>
                <option value="12">12 months</option>
              </select>
            </label>

            <label>
              Client universe
              <select defaultValue="all">
                <option value="all">All 50 clients</option>
                <option value="selected">Selected clients</option>
              </select>
            </label>
          </div>

          <button
            className="button button-primary"
            onClick={() =>
              createSimulation({
                name: simulationName,
                seed: 20260501,
                months: 24,
                fee_bps: "10",
                slippage_bps: "5",
                crash_month: 12,
                volatility_month: 9
              })
                .then(setSimulationResult)
                .catch((reason: any) =>
                  setError(reason?.response?.data?.detail ?? "Simulation failed.")
                )
            }
          >
            <Plus size={16} />
            Create simulation
            <small>Synthetic 24-month run</small>
          </button>
          {error && <p role="alert">{error}</p>}
          {simulationResult && (
            <p>
              Simulation {simulationResult.id}: {simulationResult.status}.{" "}
              {simulationResult.summary?.executed_trades ?? 0} executed trades.
            </p>
          )}
        </Panel>

        <Panel title="Simulation history">
          {simulationHistory.length === 0 ? (
            <Empty text="No simulation runs available." />
          ) : (
            <DataTable
              rows={simulationHistory.map((run) => ({
                id: String(run.id),
                name: run.name,
                profile: String(run.seed),
                capital: String(run.summary?.executed_trades ?? 0),
                status: run.status
              }))}
              rowKey="id"
              columns={[
                { key: "id", title: "RUN ID" },
                { key: "name", title: "NAME" },
                { key: "profile", title: "SEED" },
                { key: "capital", title: "EXECUTED TRADES" },
                { key: "status", title: "STATUS" }
              ]}
            />
          )}
        </Panel>
      </>
    );
  }

  if (kind === "settings") {
    return (
      <>
        <Heading title={title} description={description} />

        <Panel
          title="Application configuration"
          subtitle="Environment and integration settings"
        >
          <div className="settings-list">
            <div>
              <strong>API base URL</strong>
              <span>http://localhost:8000/api/v1</span>
            </div>

            <div>
              <strong>Execution environment</strong>
              <Badge tone="blue">Simulation only</Badge>
            </div>

            <div>
              <strong>Live trading</strong>
              <Badge tone="red">Disabled</Badge>
            </div>

            <div>
              <strong>Market data source</strong>
              <span>Deterministic synthetic fixture v1</span>
            </div>
          </div>
        </Panel>
      </>
    );
  }

  const config = configs[kind];

  if (kind === "risk") {
    return (
      <>
        <Heading title={title} description={description} />

        <div className="metric-grid">
          <div className="metric-card">
            <div className="metric-top">Policy engine</div>
            <div className="metric-value">Independent</div>
            <div className="metric-detail">Deterministic validation</div>
          </div>

          <div className="metric-card">
            <div className="metric-top">Pre-trade checks</div>
            <div className="metric-value">Required</div>
            <div className="metric-detail">Before every simulated order</div>
          </div>

          <div className="metric-card">
            <div className="metric-top">Breach tolerance</div>
            <div className="metric-value">Zero</div>
            <div className="metric-detail">
              For executed policy violations
            </div>
          </div>
        </div>

        <Panel
          title="Compliance events"
          subtitle="Events will populate from the compliance service"
        >
          <Empty text="No compliance events recorded." />
        </Panel>
      </>
    );
  }

  if (
    kind === "market" ||
    kind === "observability"
  ) {
    return (
      <>
        <Heading title={title} description={description} />

        {kind === "observability" && (
          <div className="metric-grid">
            <div className="metric-card">
              <div className="metric-top">Backend connection</div>
              <div className="metric-value">Pending</div>
              <div className="metric-detail">Health check integration</div>
            </div>

            <div className="metric-card">
              <div className="metric-top">Agent traces</div>
              <div className="metric-value">0</div>
              <div className="metric-detail">No executions recorded</div>
            </div>

            <div className="metric-card">
              <div className="metric-top">System alerts</div>
              <div className="metric-value">—</div>
              <div className="metric-detail">Awaiting telemetry</div>
            </div>
          </div>
        )}

        <Panel title={kind === "market" ? "Asset universe" : "System events"}>
          <Empty
            text={
              kind === "market"
                ? "No market data connected yet."
                : "No telemetry available yet."
            }
          />
        </Panel>
      </>
    );
  }

  return (
    <>
      <Heading title={title} description={description} />

      <Panel
        title={
          kind === "clients"
            ? "Client directory"
            : kind === "portfolios"
              ? "Portfolio holdings"
              : kind === "trades"
                ? "Order book"
                : "Audit event log"
        }
        subtitle="Preview records are illustrative and will be replaced by API data"
      >
        <div className="table-toolbar">
          <div className="search-box table-search">
            <Search size={15} />

            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search records..."
            />
          </div>

          <button className="button button-secondary">
            <SlidersHorizontal size={15} />
            Filters
          </button>

          <button className="button button-secondary">
            <Download size={15} />
            Export
          </button>
        </div>

        {loading ? (
          <Empty text="Loading live backend data..." />
        ) : error ? (
          <Empty text={error} />
        ) : config ? (
          <DataTable
            rows={(["clients", "portfolios", "trades", "audit", "market"].includes(kind) ? liveRows : config.rows).filter((row) =>
              Object.values(row).some((value) =>
                value.toLowerCase().includes(query.toLowerCase())
              )
            )}
            rowKey={config.columns[0].key}
            columns={config.columns.map((column) => ({
              key: column.key,
              title: column.title,
              render: (row: Record<string, string>) => {
                if (column.key === "status") {
                  return (
                    <Badge
                      tone={
                        row.status === "Attention"
                          ? "amber"
                          : "green"
                      }
                    >
                      {row.status}
                    </Badge>
                  );
                }

                if (column.key === "change") {
                  return (
                    <span
                      className={
                        row.change.startsWith("+")
                          ? "positive"
                          : "negative"
                      }
                    >
                      {row.change}
                    </span>
                  );
                }

                if (
                  column.key === "capital" ||
                  column.key === "value"
                ) {
                  return <strong>{row[column.key]}</strong>;
                }

                return row[column.key];
              }
            }))}
          />
        ) : (
          <Empty text="No records available yet." />
        )}
      </Panel>
    </>
  );
}

function Heading({
  title,
  description
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">PORTFOLIOMIND AI</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>

      <Badge tone="blue">SIMULATION ENVIRONMENT</Badge>
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return (
    <div className="empty-state">
      <div className="empty-state-icon">
        <ClipboardCheck size={22} />
      </div>

      <strong>{text}</strong>

      <span>
        This section will become active when its backend service is connected.
      </span>
    </div>
  );
}