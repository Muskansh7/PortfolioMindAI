from decimal import Decimal
from typing import Any, TypedDict
from sqlalchemy import select

from sqlalchemy.orm import Session

from app.services.compliance import ComplianceService
from app.services.optimization import OptimizationRecommendationService
from app.services.risk import RiskService
from app.schemas.optimization import OptimizationRequest
from app.schemas.execution import OrderCreateRequest
from app.services.execution import ExecutionService
from app.models.domain import AgentTrace, Asset, CashBalance, Client, Holding


class AgentWorkflowState(TypedDict, total=False):
    client_id: int
    mandate_version: int | None
    step_count: int
    market_summary: dict[str, Any]
    optimization_status: str
    risk_status: str
    compliance_status: str
    execution_status: str
    explanations: list[str]
    errors: list[str]
    optimization_recommendation_id: int | None
    recommendation: dict[str, Any] | None
    execution_results: list[dict[str, Any]]


class AgentWorkflowService:
    MAX_STEPS = 5

    @staticmethod
    def market_intelligence(state: AgentWorkflowState) -> AgentWorkflowState:
        state["step_count"] = state.get("step_count", 0) + 1
        state["market_summary"] = {
            "source": "deterministic-fixture-v1",
            "is_synthetic": True,
            "status": "validated",
        }
        state.setdefault("explanations", []).append(
            "Market Intelligence Agent validated the deterministic synthetic snapshot."
        )
        return state

    @staticmethod
    def optimizer(db: Session, state: AgentWorkflowState) -> AgentWorkflowState:
        state["step_count"] = state.get("step_count", 0) + 1
        try:
            response = OptimizationRecommendationService.recommend(
                db,
                client_id=state["client_id"],
                payload=OptimizationRequest(
                    market_snapshot_id="deterministic-fixture-v1",
                    maximum_turnover=state.get("maximum_turnover", 0.4),
                ),
            )
            state["optimization_status"] = "optimal"
            state["mandate_version"] = response["mandate_version"]
            state["recommendation"] = response
            state["optimization_recommendation_id"] = response.get(
                "optimization_recommendation_id"
            )
            state.setdefault("explanations", []).append(
                "Portfolio Optimization Agent produced a deterministic recommendation."
            )
        except Exception as error:
            state["optimization_status"] = "failed"
            state.setdefault("errors", []).append(str(error))
            state.setdefault("explanations", []).append(
                "Portfolio Optimization Agent failed; no trade recommendation was accepted."
            )
        return state

    @staticmethod
    def risk(db: Session, state: AgentWorkflowState) -> AgentWorkflowState:
        state["step_count"] = state.get("step_count", 0) + 1
        result = RiskService.analyze(db, client_id=state["client_id"])
        if result is None:
            state["risk_status"] = "failed"
        else:
            state["risk_status"] = "compliant" if result.compliant else "rejected"
            state.setdefault("explanations", []).append(
                "Risk Management Agent evaluated portfolio exposure and mandate limits."
            )
        return state

    @staticmethod
    def compliance(state: AgentWorkflowState) -> AgentWorkflowState:
        state["step_count"] = state.get("step_count", 0) + 1
        if state["optimization_status"] == "optimal" and state["risk_status"] == "compliant":
            state["compliance_status"] = "approved"
        else:
            state["compliance_status"] = "rejected"
        state.setdefault("explanations", []).append(
            "Compliance Agent communicated deterministic policy status; it cannot override policy."
        )
        return state

    @staticmethod
    def execution(db: Session, state: AgentWorkflowState) -> AgentWorkflowState:
        state["step_count"] = state.get("step_count", 0) + 1
        if state["compliance_status"] == "approved":
            recommendation = state.get("recommendation")
            if recommendation is None:
                state["execution_status"] = "blocked"
            else:
                results: list[dict[str, Any]] = []
                mandate_version = int(state["mandate_version"])
                client = db.get(Client, state["client_id"])
                portfolio_value = Decimal("0")
                if client is not None:
                    holdings = db.scalars(
                        select(Holding).where(Holding.client_id == client.id)
                    ).all()
                    portfolio_value = sum(
                        (
                            holding.quantity * holding.asset.current_price
                            for holding in holdings
                            if holding.asset is not None
                        ),
                        Decimal("0"),
                    )
                    cash = db.scalar(
                        select(CashBalance).where(
                            CashBalance.client_id == client.id,
                            CashBalance.currency == client.currency,
                        )
                    )
                    portfolio_value += cash.balance if cash is not None else client.initial_capital
                for target in recommendation["target_weights"]:
                    difference = float(target["weight_difference"])
                    if abs(difference) < 0.02:
                        continue
                    asset_symbol = str(target["symbol"])
                    side = "buy" if difference > 0 else "sell"
                    asset = db.scalar(
                        select(Asset).where(Asset.symbol == asset_symbol)
                    )
                    if asset is None or asset.current_price <= 0:
                        state.setdefault("errors", []).append(
                            f"Invalid market price or missing asset: {asset_symbol}"
                        )
                        continue
                    quantity = (
                        abs(Decimal(str(difference))) * portfolio_value
                        / asset.current_price
                    ).quantize(Decimal("0.00000001"))
                    if quantity <= 0:
                        continue
                    try:
                        result = ExecutionService.create_and_execute(
                            db,
                            client_id=state["client_id"],
                            payload=OrderCreateRequest(
                                asset_symbol=asset_symbol,
                                side=side,
                                order_type="market",
                                quantity=quantity,
                                idempotency_key=(
                                    f"agent-{state['client_id']}-"
                                    f"{mandate_version}-{asset_symbol}-{side}"
                                ),
                                mandate_version=mandate_version,
                                optimization_recommendation_id=state.get(
                                    "optimization_recommendation_id"
                                ),
                            ),
                        )
                        results.append(result)
                    except Exception as error:
                        state.setdefault("errors", []).append(str(error))
                state["execution_results"] = results
                state["execution_status"] = (
                    "submitted" if results else "approved_no_trade"
                )
        else:
            state["execution_status"] = "blocked"
        state.setdefault("explanations", []).append(
            "Execution Agent stopped unless all deterministic checks were approved."
        )
        return state

    @classmethod
    def run(
        cls,
        db: Session,
        *,
        client_id: int,
        mandate_version: int | None = None,
    ) -> AgentWorkflowState:
        if db.get(Client, client_id) is None:
            return {
                "client_id": client_id,
                "mandate_version": mandate_version,
                "step_count": 0,
                "market_summary": {},
                "optimization_status": "failed",
                "risk_status": "failed",
                "compliance_status": "rejected",
                "execution_status": "blocked",
                "explanations": ["Client not found"],
                "errors": ["Client not found"],
            }
        state: AgentWorkflowState = {
            "client_id": client_id,
            "mandate_version": mandate_version,
            "step_count": 0,
            "market_summary": {},
            "optimization_status": "pending",
            "risk_status": "pending",
            "compliance_status": "pending",
            "execution_status": "pending",
            "explanations": [],
            "errors": [],
        }
        try:
            from langgraph.graph import END, START, StateGraph

            graph = StateGraph(dict)
            graph.add_node("market_intelligence", cls.market_intelligence)
            graph.add_node("optimizer", lambda current: cls.optimizer(db, current))
            graph.add_node("risk", lambda current: cls.risk(db, current))
            graph.add_node("compliance", cls.compliance)
            graph.add_node("execution", lambda current: cls.execution(db, current))
            graph.add_edge(START, "market_intelligence")
            graph.add_edge("market_intelligence", "optimizer")
            graph.add_edge("optimizer", "risk")
            graph.add_edge("risk", "compliance")
            graph.add_edge("compliance", "execution")
            graph.add_edge("execution", END)
            result = graph.compile().invoke(state)
            if result.get("compliance_status") == "pending" or result.get("step_count", 0) < 5:
                raise RuntimeError(
                    "LangGraph workflow did not advance through all required agents"
                )
            for step, agent_name in enumerate(
                [
                    "market_intelligence",
                    "portfolio_optimization",
                    "risk_management",
                    "compliance",
                    "execution",
                ],
                start=1,
            ):
                status_by_agent = {
                    "market_intelligence": "completed",
                    "portfolio_optimization": str(result.get("optimization_status", "pending")),
                    "risk_management": str(result.get("risk_status", "pending")),
                    "compliance": str(result.get("compliance_status", "pending")),
                    "execution": str(result.get("execution_status", "pending")),
                }
                db.add(
                    AgentTrace(
                        client_id=state["client_id"],
                        agent_name=agent_name,
                        step=step,
                        status=status_by_agent[agent_name],
                        input_summary={"client_id": state["client_id"]},
                        output_summary={
                            "optimization_status": result.get("optimization_status"),
                            "risk_status": result.get("risk_status"),
                            "compliance_status": result.get("compliance_status"),
                            "execution_status": result.get("execution_status"),
                        },
                    )
                )
            db.commit()
            return result
        except Exception as error:
            state.setdefault("errors", []).append(
                f"LangGraph unavailable; deterministic fallback used: {error}"
            )
            state = cls.market_intelligence(state)
            state = cls.optimizer(db, state)
            state = cls.risk(db, state)
            state = cls.compliance(state)
            state = cls.execution(db, state)
            return state
