from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class OptimizationAPIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssetWeightBounds(OptimizationAPIModel):
    minimum: Decimal = Field(default=Decimal("0"), ge=0, le=1)
    maximum: Decimal = Field(default=Decimal("1"), ge=0, le=1)

    @model_validator(mode="after")
    def bounds_are_ordered(self) -> "AssetWeightBounds":
        if self.minimum > self.maximum:
            raise ValueError("minimum must not exceed maximum")
        return self


class AssetClassBounds(OptimizationAPIModel):
    minimum: Decimal = Field(default=Decimal("0"), ge=0, le=1)
    maximum: Decimal = Field(default=Decimal("1"), ge=0, le=1)

    @model_validator(mode="after")
    def bounds_are_ordered(self) -> "AssetClassBounds":
        if self.minimum > self.maximum:
            raise ValueError("minimum must not exceed maximum")
        return self


class OptimizationRequest(OptimizationAPIModel):
    market_snapshot_id: str = Field(default="deterministic-fixture-v1", min_length=1, max_length=128)
    annualization_frequency: int = Field(default=252, ge=12, le=365)
    risk_aversion: Decimal | None = Field(default=None, gt=0, le=100)
    turnover_penalty: Decimal = Field(default=Decimal("0.01"), ge=0, le=100)
    maximum_turnover: Decimal | None = Field(default=Decimal("0.40"), ge=0, le=2)
    transaction_cost_bps: Decimal = Field(default=Decimal("10"), ge=0, le=10000)
    allow_short_selling: bool = False
    asset_weight_bounds: dict[str, AssetWeightBounds] = Field(default_factory=dict)
    asset_class_bounds: dict[str, AssetClassBounds] = Field(default_factory=dict)
    issuer_limits: dict[str, Decimal] = Field(default_factory=dict)
    cash_bounds: AssetClassBounds = Field(
        default_factory=lambda: AssetClassBounds(
            minimum=Decimal("0"),
            maximum=Decimal("1"),
        )
    )

    @field_validator(
        "asset_weight_bounds",
        "asset_class_bounds",
        "issuer_limits",
    )
    @classmethod
    def normalize_keys(cls, values: dict) -> dict:
        return {str(key).strip().upper(): value for key, value in values.items()}

    @field_validator("issuer_limits")
    @classmethod
    def validate_issuer_limits(cls, values: dict[str, Decimal]) -> dict[str, Decimal]:
        normalized: dict[str, Decimal] = {}
        for issuer, limit in values.items():
            if limit <= 0 or limit > 1:
                raise ValueError("issuer limits must be greater than zero and no more than one")
            normalized[issuer] = limit
        return normalized


class TargetWeight(OptimizationAPIModel):
    symbol: str
    asset_class: str
    current_weight: Decimal
    target_weight: Decimal
    weight_difference: Decimal
    estimated_trade_value: Decimal


class OptimizationRecommendationResponse(OptimizationAPIModel):
    client_id: int
    mandate_version: int
    optimization_recommendation_id: int | None = None
    market_snapshot_id: str
    market_snapshot_as_of: datetime
    data_observations: int
    annualization_frequency: int
    target_weights: list[TargetWeight]
    expected_return: Decimal
    expected_volatility: Decimal
    turnover: Decimal
    estimated_transaction_cost: Decimal
    estimated_transaction_cost_bps: Decimal
    portfolio_value: Decimal
    solver_status: str
    optimization_explanation: str
    regularization_applied: bool
    regularization_value: Decimal
