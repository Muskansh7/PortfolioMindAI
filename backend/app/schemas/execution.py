from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExecutionAPIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrderCreateRequest(ExecutionAPIModel):
    asset_symbol: str = Field(min_length=1, max_length=20)
    side: str = Field(pattern="^(buy|sell)$")
    order_type: str = Field(pattern="^(market|limit)$")
    quantity: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    limit_price: Decimal | None = None
    idempotency_key: str = Field(min_length=1, max_length=128)
    mandate_version: int = Field(ge=1)
    optimization_recommendation_id: int | None = None
    transaction_fee_bps: Decimal = Field(default=Decimal("10"), ge=0, le=10000)
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=0, le=10000)

    @model_validator(mode="after")
    def validate_limit(self) -> "OrderCreateRequest":
        if self.order_type == "limit" and self.limit_price is None:
            raise ValueError("limit_price is required for limit orders")
        if self.order_type == "market" and self.limit_price is not None:
            raise ValueError("limit_price must be omitted for market orders")
        return self


class OrderExecutionResponse(ExecutionAPIModel):
    order_id: int
    status: str
    filled_quantity: Decimal
    average_fill_price: Decimal | None
    fees: Decimal
    compliance_decision: str
    reasons: list[str]
    transaction_ids: list[int]
    created_at: datetime
