from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class SimulationAPIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class SimulationCreateRequest(SimulationAPIModel):
    name: str = Field(default="Deterministic 50-client 24-month simulation", min_length=1, max_length=160)
    seed: int = Field(default=20260501, ge=0)
    months: int = Field(default=24, ge=1, le=24)
    fee_bps: Decimal = Field(default=Decimal("10"), ge=0, le=10000)
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=0, le=10000)
    crash_month: int | None = Field(default=12, ge=1, le=24)
    volatility_month: int | None = Field(default=9, ge=1, le=24)


class SimulationResponse(SimulationAPIModel):
    id: int
    name: str
    seed: int
    months: int
    client_count: int
    status: str
    scenario_config: dict
    summary: dict
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class WorkflowRequest(SimulationAPIModel):
    mandate_version: int | None = Field(default=None, ge=1)


class WorkflowResponse(SimulationAPIModel):
    client_id: int
    status: str
    step_count: int
    market_summary: dict
    optimization_status: str
    risk_status: str
    compliance_status: str
    execution_status: str
    explanations: list[str]
    execution_results: list[dict] = Field(default_factory=list)


class SimulationMonthResponse(SimulationAPIModel):
    id: int
    run_id: int
    client_id: int
    month_number: int
    holdings_value: Decimal
    cash_balance: Decimal
    portfolio_value: Decimal
    fees_paid: Decimal
    slippage_paid: Decimal
    executed_trades: int
    compliance_violations: int
    details: dict
    created_at: datetime


class SimulationMonthPage(SimulationAPIModel):
    items: list[SimulationMonthResponse]
    count: int


class ClientPerformanceResponse(SimulationAPIModel):
    client_id: int
    monthly: list[SimulationMonthResponse]
    count: int
