from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ComplianceAPIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TradeProposal(ComplianceAPIModel):
    asset_symbol: str = Field(min_length=1, max_length=20)
    side: str = Field(pattern="^(buy|sell)$")
    quantity: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    limit_price: Decimal | None = Field(default=None, gt=0)
    mandate_version: int = Field(ge=1)
    optimization_recommendation_id: int | None = None


class ComplianceDecisionResponse(ComplianceAPIModel):
    approved: bool
    decision: str
    mandate_version: int
    reasons: list[str]
    details: dict
    created_at: datetime


class RiskAnalysisRequest(ComplianceAPIModel):
    expected_return: Decimal | None = None
    expected_volatility: Decimal | None = None
    turnover: Decimal | None = None


class RiskAnalysisResponse(ComplianceAPIModel):
    client_id: int
    mandate_version: int
    portfolio_value: Decimal
    equity_weight: Decimal
    cash_weight: Decimal
    largest_asset_weight: Decimal
    largest_sector_weight: Decimal
    drawdown_limit: Decimal
    estimated_drawdown: Decimal
    expected_return: Decimal | None
    expected_volatility: Decimal | None
    risk_profile: str
    compliant: bool
    reasons: list[str]
