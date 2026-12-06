from datetime import datetime
from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.domain import (
    AccountStatus,
    AssetClass,
    OrderSide,
    OrderStatus,
    OrderType,
    RiskProfile,
)


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)


T = TypeVar("T")


class Page(APIModel, Generic[T]):
    items: list[T]
    total: int
    offset: int
    limit: int


class MandateCreate(APIModel):
    risk_profile: RiskProfile = RiskProfile.BALANCED
    investment_objective: str = Field(min_length=3, max_length=500)
    investment_horizon_months: int = Field(ge=1, le=1200)
    minimum_equity: Decimal = Field(ge=0, le=1, max_digits=6, decimal_places=5)
    maximum_equity: Decimal = Field(ge=0, le=1, max_digits=6, decimal_places=5)
    maximum_single_asset_weight: Decimal = Field(gt=0, le=1, max_digits=6, decimal_places=5)
    maximum_sector_weight: Decimal = Field(gt=0, le=1, max_digits=6, decimal_places=5)
    maximum_drawdown_limit: Decimal = Field(gt=0, le=1, max_digits=6, decimal_places=5)
    liquidity_requirement: Decimal = Field(ge=0, le=1, max_digits=6, decimal_places=5)
    permitted_asset_classes: list[AssetClass] = Field(min_length=1)
    restricted_assets: list[str] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def equity_range_is_ordered(self) -> "MandateCreate":
        if self.minimum_equity > self.maximum_equity:
            raise ValueError("minimum_equity must not exceed maximum_equity")
        return self

    @field_validator("investment_objective")
    @classmethod
    def strip_objective(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("investment_objective must contain at least 3 non-whitespace characters")
        return value

    @field_validator("restricted_assets")
    @classmethod
    def normalize_restricted_symbols(cls, values: list[str]) -> list[str]:
        normalized = [value.strip().upper() for value in values]
        if any(not value or len(value) > 20 for value in normalized):
            raise ValueError("restricted asset symbols must contain 1 to 20 characters")
        if len(normalized) != len(set(normalized)):
            raise ValueError("restricted asset symbols must be unique")
        return normalized


class MandateResponse(MandateCreate):
    id: int
    client_id: int
    version: int
    effective_at: datetime
    created_at: datetime


class ClientCreate(APIModel):
    name: str = Field(
        min_length=1,
        max_length=160,
        description="Client display name",
        examples=["Alex Morgan"],
    )
    email: EmailStr = Field(
        description="Unique valid email address, for example alex@example.com",
        examples=["alex@example.com"],
    )
    initial_capital: Decimal = Field(
        ge=0,
        max_digits=20,
        decimal_places=2,
        description="Starting portfolio capital in the client's currency",
        examples=["125000.00"],
    )
    currency: str = Field(
        default="USD",
        min_length=3,
        max_length=3,
        pattern="^[A-Za-z]{3}$",
        description="ISO-style three-letter currency code",
        examples=["USD"],
    )
    initial_mandate: MandateCreate = Field(
        default_factory=lambda: MandateCreate(
            investment_objective="Long-term diversified growth",
            investment_horizon_months=60,
            minimum_equity=Decimal("0.30"),
            maximum_equity=Decimal("0.70"),
            maximum_single_asset_weight=Decimal("0.10"),
            maximum_sector_weight=Decimal("0.25"),
            maximum_drawdown_limit=Decimal("0.20"),
            liquidity_requirement=Decimal("0.05"),
            permitted_asset_classes=[AssetClass.EQUITY, AssetClass.FIXED_INCOME, AssetClass.CASH],
        )
    )

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class ClientResponse(APIModel):
    id: int
    name: str
    email: EmailStr
    account_status: AccountStatus
    initial_capital: Decimal
    currency: str
    created_at: datetime


class AssetCreate(APIModel):
    symbol: str = Field(min_length=1, max_length=20, pattern="^[A-Za-z0-9._-]+$")
    name: str = Field(min_length=1, max_length=160)
    asset_class: AssetClass
    sector: str | None = Field(default=None, max_length=80)
    currency: str = Field(default="USD", min_length=3, max_length=3, pattern="^[A-Za-z]{3}$")
    is_active: bool = True
    current_price: Decimal = Field(default=Decimal("0"), ge=0, max_digits=20, decimal_places=8)

    @field_validator("symbol", "currency")
    @classmethod
    def uppercase_codes(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("name")
    @classmethod
    def strip_asset_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value


class AssetResponse(APIModel):
    id: int
    symbol: str
    name: str
    asset_class: AssetClass
    sector: str | None
    currency: str
    is_active: bool
    current_price: Decimal
    price_updated_at: datetime | None


class HoldingResponse(APIModel):
    id: int
    asset_id: int
    symbol: str
    name: str
    asset_class: AssetClass
    sector: str | None
    currency: str
    quantity: Decimal
    average_cost: Decimal
    current_price: Decimal
    market_value: Decimal
    cost_basis: Decimal
    updated_at: datetime


class PortfolioCurrencyTotals(APIModel):
    total_market_value: Decimal
    total_cost_basis: Decimal
    unrealized_pnl: Decimal


class PortfolioResponse(APIModel):
    client_id: int
    currency: str
    holdings: list[HoldingResponse]
    totals_by_currency: dict[str, PortfolioCurrencyTotals]
    as_of: datetime


class OrderCreate(APIModel):
    client_id: int = Field(ge=1)
    asset_id: int = Field(ge=1)
    side: OrderSide
    order_type: OrderType
    quantity: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    limit_price: Decimal | None = Field(default=None, gt=0, max_digits=20, decimal_places=8)
    idempotency_key: str = Field(min_length=1, max_length=128)

    @field_validator("idempotency_key")
    @classmethod
    def strip_idempotency_key(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("idempotency_key must not be blank")
        return value

    @model_validator(mode="after")
    def require_limit_price_for_limit_order(self) -> "OrderCreate":
        if self.order_type == OrderType.LIMIT and self.limit_price is None:
            raise ValueError("limit_price is required for limit orders")
        if self.order_type == OrderType.MARKET and self.limit_price is not None:
            raise ValueError("limit_price must be omitted for market orders")
        return self


class OrderResponse(APIModel):
    id: int
    client_id: int
    asset_id: int
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    limit_price: Decimal | None
    status: OrderStatus
    idempotency_key: str
    approved_mandate_version: int | None
    created_at: datetime
    updated_at: datetime


class DashboardSummary(APIModel):
    total_clients: int
    active_clients: int
    active_assets: int
    pending_orders: int
    initial_capital_by_currency: dict[str, Decimal]
    as_of: datetime


class AuditEventResponse(APIModel):
    id: int
    client_id: int | None
    event_type: str
    actor: str
    entity_type: str
    entity_id: str
    details: dict
    timestamp: datetime
    correlation_id: str | None
