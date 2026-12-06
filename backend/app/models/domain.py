from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AccountStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class RiskProfile(str, Enum):
    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    BALANCED = "balanced"
    GROWTH = "growth"
    AGGRESSIVE = "aggressive"


class AssetClass(str, Enum):
    EQUITY = "equity"
    FIXED_INCOME = "fixed_income"
    CASH = "cash"
    COMMODITY = "commodity"
    REAL_ESTATE = "real_estate"
    ALTERNATIVE = "alternative"


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


class OrderStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    FILLED = "filled"


def enum_type(enum_class: type[Enum], name: str) -> SqlEnum:
    return SqlEnum(
        enum_class,
        name=name,
        native_enum=False,
        values_callable=lambda enum_values: [item.value for item in enum_values],
        length=32,
    )


class Client(Base):
    __tablename__ = "clients"
    __table_args__ = (
        CheckConstraint("initial_capital >= 0", name="ck_clients_initial_capital_nonnegative"),
        Index("ix_clients_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    account_status: Mapped[AccountStatus] = mapped_column(
        enum_type(AccountStatus, "account_status"), default=AccountStatus.ACTIVE, nullable=False
    )
    initial_capital: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    mandates: Mapped[list["InvestmentMandate"]] = relationship(
        back_populates="client", cascade="all, delete-orphan", order_by="InvestmentMandate.version"
    )
    holdings: Mapped[list["Holding"]] = relationship(
        back_populates="client", cascade="all, delete-orphan"
    )
    orders: Mapped[list["Order"]] = relationship(back_populates="client", cascade="all, delete-orphan")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="client")
    audit_events: Mapped[list["AuditEvent"]] = relationship(back_populates="client")


class InvestmentMandate(Base):
    __tablename__ = "investment_mandates"
    __table_args__ = (
        UniqueConstraint("client_id", "version", name="uq_mandates_client_version"),
        CheckConstraint("version > 0", name="ck_mandates_version_positive"),
        CheckConstraint(
            "minimum_equity >= 0 AND maximum_equity <= 1 AND minimum_equity <= maximum_equity",
            name="ck_mandates_equity_range",
        ),
        CheckConstraint(
            "maximum_single_asset_weight > 0 AND maximum_single_asset_weight <= 1",
            name="ck_mandates_single_asset_weight",
        ),
        CheckConstraint(
            "maximum_sector_weight > 0 AND maximum_sector_weight <= 1",
            name="ck_mandates_sector_weight",
        ),
        CheckConstraint(
            "maximum_drawdown_limit > 0 AND maximum_drawdown_limit <= 1",
            name="ck_mandates_drawdown_limit",
        ),
        CheckConstraint(
            "liquidity_requirement >= 0 AND liquidity_requirement <= 1",
            name="ck_mandates_liquidity_requirement",
        ),
        Index("ix_mandates_client_effective_at", "client_id", "effective_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_profile: Mapped[RiskProfile] = mapped_column(
        enum_type(RiskProfile, "risk_profile"), nullable=False
    )
    investment_objective: Mapped[str] = mapped_column(String(500), nullable=False)
    investment_horizon_months: Mapped[int] = mapped_column(Integer, nullable=False)
    minimum_equity: Mapped[Decimal] = mapped_column(Numeric(6, 5), nullable=False)
    maximum_equity: Mapped[Decimal] = mapped_column(Numeric(6, 5), nullable=False)
    maximum_single_asset_weight: Mapped[Decimal] = mapped_column(Numeric(6, 5), nullable=False)
    maximum_sector_weight: Mapped[Decimal] = mapped_column(Numeric(6, 5), nullable=False)
    maximum_drawdown_limit: Mapped[Decimal] = mapped_column(Numeric(6, 5), nullable=False)
    liquidity_requirement: Mapped[Decimal] = mapped_column(Numeric(6, 5), nullable=False)
    permitted_asset_classes: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    restricted_assets: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    client: Mapped[Client] = relationship(back_populates="mandates")


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        CheckConstraint("current_price >= 0", name="ck_assets_current_price_nonnegative"),
        Index("ix_assets_asset_class_sector", "asset_class", "sector"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    asset_class: Mapped[AssetClass] = mapped_column(enum_type(AssetClass, "asset_class"), nullable=False)
    sector: Mapped[str | None] = mapped_column(String(80))
    issuer: Mapped[str | None] = mapped_column(String(160))
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    current_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0"), nullable=False)
    price_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    holdings: Mapped[list["Holding"]] = relationship(back_populates="asset")
    orders: Mapped[list["Order"]] = relationship(back_populates="asset")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="asset")


class Holding(Base):
    __tablename__ = "holdings"
    __table_args__ = (
        UniqueConstraint("client_id", "asset_id", name="uq_holdings_client_asset"),
        CheckConstraint("quantity >= 0", name="ck_holdings_quantity_nonnegative"),
        CheckConstraint("average_cost >= 0", name="ck_holdings_average_cost_nonnegative"),
        Index("ix_holdings_client_id", "client_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    average_cost: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    client: Mapped[Client] = relationship(back_populates="holdings")
    asset: Mapped[Asset] = relationship(back_populates="holdings")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_orders_idempotency_key"),
        CheckConstraint("quantity > 0", name="ck_orders_quantity_positive"),
        CheckConstraint("limit_price IS NULL OR limit_price > 0", name="ck_orders_limit_price_positive"),
        Index("ix_orders_client_created_at", "client_id", "created_at"),
        Index("ix_orders_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False)
    side: Mapped[OrderSide] = mapped_column(enum_type(OrderSide, "order_side"), nullable=False)
    order_type: Mapped[OrderType] = mapped_column(enum_type(OrderType, "order_type"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    limit_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    status: Mapped[OrderStatus] = mapped_column(
        enum_type(OrderStatus, "order_status"), default=OrderStatus.PENDING, nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    approved_mandate_version: Mapped[int | None] = mapped_column(Integer)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    filled_quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), default=Decimal("0"), nullable=False)
    average_fill_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    fees: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    client: Mapped[Client] = relationship(back_populates="orders")
    asset: Mapped[Asset] = relationship(back_populates="orders")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="order")


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_transactions_quantity_positive"),
        CheckConstraint("price >= 0 AND fees >= 0 AND total_amount >= 0", name="ck_transactions_amounts_nonnegative"),
        Index("ix_transactions_client_created_at", "client_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="RESTRICT"), nullable=False)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    fees: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    client: Mapped[Client] = relationship(back_populates="transactions")
    order: Mapped[Order | None] = relationship(back_populates="transactions")
    asset: Mapped[Asset] = relationship(back_populates="transactions")


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_client_timestamp", "client_id", "timestamp"),
        Index("ix_audit_event_type_timestamp", "event_type", "timestamp"),
        Index("ix_audit_correlation_id", "correlation_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(128))

    client: Mapped[Client | None] = relationship(back_populates="audit_events")


class CashBalance(Base):
    __tablename__ = "cash_balances"
    __table_args__ = (
        UniqueConstraint("client_id", "currency", name="uq_cash_client_currency"),
        CheckConstraint("balance >= 0", name="ck_cash_balance_nonnegative"),
        Index("ix_cash_client_currency", "client_id", "currency"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class OptimizationRecommendation(Base):
    __tablename__ = "optimization_recommendations"
    __table_args__ = (
        UniqueConstraint("client_id", "mandate_version", "market_snapshot_id", name="uq_recommendation_source"),
        Index("ix_recommendations_client_created", "client_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    mandate_version: Mapped[int] = mapped_column(Integer, nullable=False)
    market_snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    target_weights: Mapped[dict] = mapped_column(JSON, nullable=False)
    expected_return: Mapped[Decimal] = mapped_column(Numeric(20, 12), nullable=False)
    expected_volatility: Mapped[Decimal] = mapped_column(Numeric(20, 12), nullable=False)
    turnover: Mapped[Decimal] = mapped_column(Numeric(20, 12), nullable=False)
    solver_status: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ComplianceDecision(Base):
    __tablename__ = "compliance_decisions"
    __table_args__ = (
        Index("ix_compliance_client_created", "client_id", "created_at"),
        Index("ix_compliance_decision", "decision"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    mandate_version: Mapped[int] = mapped_column(Integer, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reasons: Mapped[list] = mapped_column(JSON, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"
    __table_args__ = (
        Index("ix_simulation_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    months: Mapped[int] = mapped_column(Integer, nullable=False)
    client_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    scenario_config: Mapped[dict] = mapped_column(JSON, nullable=False)
    summary: Mapped[dict] = mapped_column(JSON, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SimulationMonth(Base):
    __tablename__ = "simulation_months"
    __table_args__ = (
        UniqueConstraint("run_id", "month_number", "client_id", name="uq_simulation_month_client"),
        Index("ix_simulation_month_run", "run_id", "month_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id", ondelete="CASCADE"), nullable=False)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    month_number: Mapped[int] = mapped_column(Integer, nullable=False)
    holdings_value: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    portfolio_value: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    fees_paid: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0"), nullable=False)
    slippage_paid: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0"), nullable=False)
    executed_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    compliance_violations: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AgentTrace(Base):
    __tablename__ = "agent_traces"
    __table_args__ = (
        Index("ix_agent_trace_run", "run_id", "step"),
        Index("ix_agent_trace_client", "client_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("simulation_runs.id", ondelete="SET NULL"))
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id", ondelete="SET NULL"))
    agent_name: Mapped[str] = mapped_column(String(80), nullable=False)
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    input_summary: Mapped[dict] = mapped_column(JSON, nullable=False)
    output_summary: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
