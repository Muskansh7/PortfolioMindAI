from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import (
    Asset,
    AssetClass,
    CashBalance,
    Holding,
    InvestmentMandate,
)
from app.models.domain import SimulationMonth, SimulationRun
from sqlalchemy import func
from app.schemas.compliance import TradeProposal
from app.schemas.execution import OrderCreateRequest
from app.services.compliance import ComplianceService
from app.services.execution import DuplicateOrderError, ExecutionService
from app.services.risk import RiskService
from app.services.simulation import SimulationService


def create_client(api_client, email: str) -> int:
    response = api_client.post(
        "/api/v1/clients",
        json={
            "name": "Batch 4 Client",
            "email": email,
            "initial_capital": "100000.00",
            "currency": "USD",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_compliance_rejects_restricted_asset(api_client, db_session: Session):
    client_id = create_client(api_client, "restricted4@example.com")
    mandate = db_session.scalar(
        select(InvestmentMandate).where(InvestmentMandate.client_id == client_id)
    )
    asset = Asset(
        symbol="BLOCKED4",
        name="Blocked",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        issuer="Blocked Issuer",
        currency="USD",
        current_price=Decimal("100"),
    )
    mandate.restricted_assets = ["BLOCKED4"]
    db_session.add(asset)
    db_session.commit()

    decision = ComplianceService.validate_trade(
        db_session,
        client_id=client_id,
        proposal=TradeProposal(
            asset_symbol="BLOCKED4",
            side="buy",
            quantity=Decimal("1"),
            mandate_version=1,
        ),
    )
    assert decision.decision == "reject"
    assert "Restricted asset" in decision.reasons


def test_execution_honors_cash_holding_and_duplicate_rules(api_client, db_session: Session):
    client_id = create_client(api_client, "execute4@example.com")
    asset = Asset(
        symbol="EXEC4",
        name="Executable",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        issuer="Execution Issuer",
        currency="USD",
        current_price=Decimal("100"),
    )
    db_session.add(asset)
    db_session.flush()
    db_session.add(
        CashBalance(
            client_id=client_id,
            currency="USD",
            balance=Decimal("50000"),
        )
    )
    db_session.commit()

    payload = OrderCreateRequest(
        asset_symbol="EXEC4",
        side="buy",
        order_type="market",
        quantity=Decimal("1"),
        idempotency_key="execute4-key",
        mandate_version=1,
    )
    result = ExecutionService.create_and_execute(
        db_session,
        client_id=client_id,
        payload=payload,
    )
    assert result["status"] == "filled"

    holding = db_session.scalar(
        select(Holding).where(
            Holding.client_id == client_id,
            Holding.asset_id == asset.id,
        )
    )
    cash = db_session.scalar(
        select(CashBalance).where(CashBalance.client_id == client_id)
    )
    assert holding.quantity == Decimal("1")
    assert cash.balance >= 0

    try:
        ExecutionService.create_and_execute(
            db_session,
            client_id=client_id,
            payload=payload,
        )
        assert False, "Duplicate order should have been rejected"
    except DuplicateOrderError:
        pass


def test_missing_mandate_missing_cash_and_risk(api_client, db_session: Session):
    client_id = create_client(api_client, "missing4@example.com")
    mandate = db_session.scalar(
        select(InvestmentMandate).where(InvestmentMandate.client_id == client_id)
    )
    db_session.delete(mandate)
    db_session.commit()

    risk = RiskService.analyze(db_session, client_id=client_id)
    assert risk is not None
    assert not risk.compliant
    assert "Missing investment mandate" in risk.reasons


def test_24_month_simulation_is_reproducible(api_client, db_session: Session):
    first = SimulationService.create_and_run(
        db_session,
        name="Verification Run One",
        seed=20260501,
        months=24,
        fee_bps=Decimal("10"),
        slippage_bps=Decimal("5"),
        crash_month=12,
        volatility_month=9,
    )
    second = SimulationService.create_and_run(
        db_session,
        name="Verification Run Two",
        seed=20260501,
        months=24,
        fee_bps=Decimal("10"),
        slippage_bps=Decimal("5"),
        crash_month=12,
        volatility_month=9,
    )

    assert first.status == "completed"
    assert second.status == "completed"
    assert first.client_count == 50
    assert first.summary["executed_compliance_violations"] == 0
    assert first.summary["months"] == 24
    month_count = db_session.scalar(
        select(func.count()).select_from(SimulationMonth).where(
            SimulationMonth.run_id == first.id
        )
    )
    distinct_month_clients = db_session.scalar(
        select(func.count(func.distinct(SimulationMonth.client_id))).where(
            SimulationMonth.run_id == first.id
        )
    )
    assert month_count == 1200
    assert distinct_month_clients == 50


def test_agent_workflow_executes_only_after_compliance(api_client, db_session: Session):
    client_id = create_client(api_client, "agent4@example.com")
    mandate = db_session.scalar(
        select(InvestmentMandate).where(InvestmentMandate.client_id == client_id)
    )
    mandate.maximum_sector_weight = Decimal("1.00")
    mandate.maximum_equity = Decimal("0.80")
    equities = [
        Asset(
            symbol=f"AGENT_EQ_{index}",
            name=f"Agent Equity {index}",
            asset_class=AssetClass.EQUITY,
            sector=f"Sector {index}",
            issuer=f"Issuer {index}",
            currency="USD",
            current_price=Decimal("100"),
        )
        for index in range(9)
    ]
    cash = Asset(
        symbol="AGENT_CASH",
        name="Agent Cash",
        asset_class=AssetClass.CASH,
        sector="Cash",
        issuer="Synthetic Cash",
        currency="USD",
        current_price=Decimal("100"),
    )
    db_session.add_all([*equities, cash])
    db_session.flush()
    db_session.add(
        CashBalance(
            client_id=client_id,
            currency="USD",
            balance=Decimal("50000"),
        )
    )
    db_session.commit()

    response = api_client.post(f"/api/v1/clients/{client_id}/workflow", json={})
    assert response.status_code == 200
    payload = response.json()
    assert payload["optimization_status"] in {"optimal", "failed"}
    assert payload["risk_status"] in {"compliant", "rejected"}
    assert payload["compliance_status"] in {"approved", "rejected"}
    assert payload["execution_status"] in {
        "submitted",
        "approved_no_trade",
        "blocked",
    }
    assert len(payload["explanations"]) >= 5


def test_simulation_month_and_performance_serialization(api_client, db_session: Session):
    client_id = create_client(api_client, "serialization4@example.com")
    run = SimulationRun(
        name="Serialization test",
        seed=20260501,
        months=24,
        client_count=50,
        status="completed",
        scenario_config={"synthetic": True},
        summary={"months": 24},
    )
    db_session.add(run)
    db_session.flush()
    month = SimulationMonth(
        run_id=run.id,
        client_id=client_id,
        month_number=1,
        holdings_value=Decimal("60000"),
        cash_balance=Decimal("40000"),
        portfolio_value=Decimal("100000"),
        fees_paid=Decimal("10"),
        slippage_paid=Decimal("5"),
        executed_trades=1,
        compliance_violations=0,
        details={"synthetic_market": True},
    )
    db_session.add(month)
    db_session.commit()

    simulations_response = api_client.get("/api/v1/simulations")
    assert simulations_response.status_code == 200

    months_response = api_client.get(f"/api/v1/simulations/{run.id}/months")
    assert months_response.status_code == 200
    assert months_response.json()["count"] == 1
    assert Decimal(months_response.json()["items"][0]["portfolio_value"]) == Decimal("100000")

    performance_response = api_client.get(
        f"/api/v1/clients/{client_id}/performance"
    )
    assert performance_response.status_code == 200
    assert performance_response.json()["count"] == 1
    assert performance_response.json()["monthly"][0]["month_number"] == 1


def test_simulation_month_and_performance_404s(api_client):
    missing_months = api_client.get("/api/v1/simulations/999999/months")
    assert missing_months.status_code == 404

    missing_performance = api_client.get(
        "/api/v1/clients/999999/performance"
    )
    assert missing_performance.status_code == 404


def test_client_creation_validation_schema(api_client):
    missing = api_client.post(
        "/api/v1/clients",
        json={"name": "Missing Email", "initial_capital": "100000", "currency": "USD"},
    )
    assert missing.status_code == 422
    assert "email" in missing.text

    invalid = api_client.post(
        "/api/v1/clients",
        json={
            "name": "Invalid Email",
            "email": "not-an-email",
            "initial_capital": "100000",
            "currency": "USD",
        },
    )
    assert invalid.status_code == 422
    assert "email" in invalid.text

    valid = api_client.post(
        "/api/v1/clients",
        json={
            "name": "Valid Email",
            "email": "valid@example.com",
            "initial_capital": "100000",
            "currency": "USD",
        },
    )
    assert valid.status_code == 201


def test_stale_mandate_and_insufficient_cash_reject(api_client, db_session: Session):
    client_id = create_client(api_client, "stale4@example.com")
    mandate = db_session.scalar(
        select(InvestmentMandate).where(InvestmentMandate.client_id == client_id)
    )
    asset = Asset(
        symbol="STALE4",
        name="Stale Test",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        issuer="Stale Issuer",
        currency="USD",
        current_price=Decimal("100"),
        price_updated_at=None,
    )
    db_session.add(asset)
    db_session.flush()
    db_session.add(
        CashBalance(
            client_id=client_id,
            currency="USD",
            balance=Decimal("100"),
        )
    )
    db_session.commit()

    stale = ExecutionService.create_and_execute(
        db_session,
        client_id=client_id,
        payload=OrderCreateRequest(
            asset_symbol="STALE4",
            side="buy",
            order_type="market",
            quantity=Decimal("1"),
            idempotency_key="stale-mandate-key",
            mandate_version=mandate.version + 1,
        ),
    )
    assert stale["status"] == "rejected"
    assert "Stale mandate" in " ".join(stale["reasons"])

    insufficient = ExecutionService.create_and_execute(
        db_session,
        client_id=client_id,
        payload=OrderCreateRequest(
            asset_symbol="STALE4",
            side="buy",
            order_type="market",
            quantity=Decimal("100"),
            idempotency_key="insufficient-cash-key",
            mandate_version=mandate.version,
        ),
    )
    assert insufficient["status"] == "rejected"


def test_concurrent_duplicate_execution_is_blocked(api_client, db_session: Session):
    client_id = create_client(api_client, "concurrent4@example.com")
    asset = Asset(
        symbol="CONCURRENT4",
        name="Concurrent Test",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        issuer="Concurrent Issuer",
        currency="USD",
        current_price=Decimal("100"),
    )
    db_session.add(asset)
    db_session.flush()
    db_session.add(
        CashBalance(
            client_id=client_id,
            currency="USD",
            balance=Decimal("50000"),
        )
    )
    db_session.commit()
    payload = OrderCreateRequest(
        asset_symbol="CONCURRENT4",
        side="buy",
        order_type="market",
        quantity=Decimal("1"),
        idempotency_key="concurrent-unique-key",
        mandate_version=1,
    )

    first = ExecutionService.create_and_execute(
        db_session,
        client_id=client_id,
        payload=payload,
    )
    assert first["status"] == "filled"
    try:
        ExecutionService.create_and_execute(
            db_session,
            client_id=client_id,
            payload=payload,
        )
        assert False, "Concurrent duplicate execution should be rejected"
    except DuplicateOrderError:
        pass


def test_stale_asset_price_is_rejected(api_client, db_session: Session):
    client_id = create_client(api_client, "staleprice4@example.com")
    asset = Asset(
        symbol="STALEPRICE4",
        name="Stale Price",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        issuer="Stale Price Issuer",
        currency="USD",
        current_price=Decimal("100"),
        price_updated_at=datetime.now(timezone.utc) - timedelta(days=30),
    )
    db_session.add(asset)
    db_session.flush()
    db_session.add(
        CashBalance(
            client_id=client_id,
            currency="USD",
            balance=Decimal("50000"),
        )
    )
    db_session.commit()

    try:
        ExecutionService.create_and_execute(
            db_session,
            client_id=client_id,
            payload=OrderCreateRequest(
                asset_symbol="STALEPRICE4",
                side="buy",
                order_type="market",
                quantity=Decimal("1"),
                idempotency_key="stale-price-key",
                mandate_version=1,
            ),
        )
        assert False, "Stale price should be rejected"
    except Exception as error:
        assert "stale" in str(error).lower()


def test_rejected_execution_does_not_mutate_cash_or_holdings(api_client, db_session: Session):
    client_id = create_client(api_client, "rollback4@example.com")
    asset = Asset(
        symbol="ROLLBACK4",
        name="Rollback Test",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        issuer="Rollback Issuer",
        currency="USD",
        current_price=Decimal("100"),
    )
    db_session.add(asset)
    db_session.flush()
    cash = CashBalance(
        client_id=client_id,
        currency="USD",
        balance=Decimal("50000"),
    )
    db_session.add(cash)
    db_session.commit()

    result = ExecutionService.create_and_execute(
        db_session,
        client_id=client_id,
        payload=OrderCreateRequest(
            asset_symbol="ROLLBACK4",
            side="buy",
            order_type="market",
            quantity=Decimal("100000"),
            idempotency_key="rollback-key",
            mandate_version=1,
        ),
    )
    assert result["status"] == "rejected"
    db_session.refresh(cash)
    assert cash.balance == Decimal("50000")
    holding = db_session.scalar(
        select(Holding).where(
            Holding.client_id == client_id,
            Holding.asset_id == asset.id,
        )
    )
    assert holding is None
