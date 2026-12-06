from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.domain import Asset, AssetClass, Holding, InvestmentMandate


def create_client(api_client, email: str = "alex@example.com") -> int:
    response = api_client.post(
        "/api/v1/clients",
        json={
            "name": "Alex Morgan",
            "email": email,
            "initial_capital": "125000.00",
            "currency": "USD",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_client_creation_also_creates_initial_mandate(api_client):
    client_id = create_client(api_client)
    mandate_response = api_client.get(f"/api/v1/clients/{client_id}/mandate")

    assert mandate_response.status_code == 200
    assert mandate_response.json()["version"] == 1
    assert mandate_response.json()["client_id"] == client_id


def test_duplicate_client_email_returns_conflict(api_client):
    create_client(api_client)

    response = api_client.post(
        "/api/v1/clients",
        json={
            "name": "Another Client",
            "email": "ALEX@example.com",
            "initial_capital": "1000.00",
            "currency": "USD",
        },
    )

    assert response.status_code == 409


def test_invalid_mandate_equity_bounds_are_rejected(api_client):
    client_id = create_client(api_client)

    response = api_client.post(
        f"/api/v1/clients/{client_id}/mandate",
        json={
            "investment_objective": "Growth",
            "investment_horizon_months": 60,
            "minimum_equity": "0.8",
            "maximum_equity": "0.3",
            "maximum_single_asset_weight": "0.1",
            "maximum_sector_weight": "0.2",
            "maximum_drawdown_limit": "0.2",
            "liquidity_requirement": "0.05",
            "permitted_asset_classes": ["equity"],
        },
    )

    assert response.status_code == 422


def test_portfolio_returns_database_holdings_and_currency_totals(api_client, db_session: Session):
    client_id = create_client(api_client)
    asset = Asset(
        symbol="TEST1",
        name="Test Equity",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        currency="USD",
        current_price=Decimal("12.50"),
    )
    db_session.add(asset)
    db_session.flush()
    db_session.add(
        Holding(
            client_id=client_id,
            asset_id=asset.id,
            quantity=Decimal("4"),
            average_cost=Decimal("10"),
        )
    )
    db_session.commit()

    response = api_client.get(f"/api/v1/clients/{client_id}/portfolio")

    assert response.status_code == 200
    payload = response.json()
    assert Decimal(payload["holdings"][0]["market_value"]) == Decimal("50")
    assert Decimal(payload["totals_by_currency"]["USD"]["total_cost_basis"]) == Decimal("40")
    assert Decimal(payload["totals_by_currency"]["USD"]["unrealized_pnl"]) == Decimal("10")


def test_holding_client_asset_pair_is_unique(api_client, db_session: Session):
    client_id = create_client(api_client)
    asset = Asset(
        symbol="TEST2",
        name="Unique Holding Test",
        asset_class=AssetClass.EQUITY,
        currency="USD",
    )
    db_session.add(asset)
    db_session.flush()
    for _ in range(2):
        db_session.add(
            Holding(
                client_id=client_id,
                asset_id=asset.id,
                quantity=Decimal("1"),
                average_cost=Decimal("1"),
            )
        )
        if _ == 0:
            db_session.commit()

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_docs_and_openapi_are_available(api_client):
    assert api_client.get("/docs").status_code == 200
    openapi = api_client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert {
        "/api/v1/health",
        "/api/v1/clients",
        "/api/v1/clients/{client_id}",
        "/api/v1/clients/{client_id}/mandate",
        "/api/v1/clients/{client_id}/portfolio",
        "/api/v1/clients/{client_id}/optimization/recommendation",
        "/api/v1/assets",
        "/api/v1/orders",
        "/api/v1/audit",
        "/api/v1/dashboard/summary",
    }.issubset(paths)


def test_asset_creation_and_duplicate_symbol_conflict(api_client):
    payload = {
        "symbol": "test3",
        "name": "Synthetic Test Asset",
        "asset_class": "equity",
        "currency": "USD",
        "current_price": "15.25",
    }

    created = api_client.post("/api/v1/assets", json=payload)
    duplicate = api_client.post("/api/v1/assets", json=payload)

    assert created.status_code == 201
    assert created.json()["symbol"] == "TEST3"
    assert duplicate.status_code == 409
    assert api_client.get("/api/v1/assets").json()["total"] == 1


def test_health_dashboard_orders_and_audit_endpoints(api_client):
    client_id = create_client(api_client)

    assert api_client.get("/api/v1/health").json()["database"] == "connected"
    assert api_client.get("/api/v1/orders").json()["total"] == 0
    audit = api_client.get(f"/api/v1/audit?client_id={client_id}").json()
    assert audit["total"] == 1
    assert audit["items"][0]["event_type"] == "client.created"
    summary = api_client.get("/api/v1/dashboard/summary").json()
    assert summary["total_clients"] == 1
    assert summary["initial_capital_by_currency"]["USD"] == "125000.00"


def test_optimization_recommendation_api(api_client, db_session: Session):
    client_id = create_client(api_client, "optimizer@example.com")
    equities = [
        Asset(
            symbol=f"OPT_EQUITY_{index}",
            name=f"Optimized Equity {index}",
            asset_class=AssetClass.EQUITY,
            sector=f"Sector {index}",
            currency="USD",
            current_price=Decimal("100"),
            is_active=True,
        )
        for index in range(9)
    ]
    cash = Asset(
        symbol="OPT_CASH",
        name="Optimized Cash",
        asset_class=AssetClass.CASH,
        sector="Cash",
        currency="USD",
        current_price=Decimal("100"),
        is_active=True,
    )
    db_session.add_all([*equities, cash])
    db_session.commit()
    db_session.add(
        Holding(
            client_id=client_id,
            asset_id=cash.id,
            quantity=Decimal("125000"),
            average_cost=Decimal("100"),
        )
    )
    mandate = db_session.scalar(
        select(InvestmentMandate).where(InvestmentMandate.client_id == client_id)
    )
    mandate.maximum_equity = Decimal("0.80")
    mandate.maximum_sector_weight = Decimal("1.00")
    db_session.commit()

    response = api_client.post(
        f"/api/v1/clients/{client_id}/optimization/recommendation",
        json={
            "market_snapshot_id": "deterministic-fixture-v1",
            "annualization_frequency": 252,
            "maximum_turnover": "2.0",
            "transaction_cost_bps": "10",
        },
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["solver_status"] == "optimal"
    assert payload["mandate_version"] == 1
    assert len(payload["target_weights"]) == 10
    assert abs(sum(Decimal(item["target_weight"]) for item in payload["target_weights"]) - Decimal("1")) < Decimal("0.000001")
    assert Decimal(payload["turnover"]) >= 0
    assert Decimal(payload["estimated_transaction_cost"]) >= 0
    assert "not realized performance" in payload["optimization_explanation"]


def test_optimization_rejects_unknown_market_snapshot(api_client):
    client_id = create_client(api_client, "snapshot@example.com")
    response = api_client.post(
        f"/api/v1/clients/{client_id}/optimization/recommendation",
        json={"market_snapshot_id": "unknown-snapshot"},
    )
    assert response.status_code == 422


def test_optimization_rejects_missing_client(api_client):
    response = api_client.post(
        "/api/v1/clients/99999/optimization/recommendation",
        json={},
    )
    assert response.status_code == 404


def test_optimization_rejects_no_eligible_assets(api_client, db_session: Session):
    client_id = create_client(api_client, "noeligible@example.com")
    equity = Asset(
        symbol="NOELIGIBLE",
        name="Restricted Equity",
        asset_class=AssetClass.EQUITY,
        sector="Technology",
        currency="USD",
        current_price=Decimal("100"),
    )
    db_session.add(equity)
    db_session.flush()
    mandate = db_session.scalar(
        select(InvestmentMandate).where(InvestmentMandate.client_id == client_id)
    )
    mandate.restricted_assets = ["NOELIGIBLE"]
    db_session.commit()

    response = api_client.post(
        f"/api/v1/clients/{client_id}/optimization/recommendation",
        json={},
    )
    assert response.status_code == 422
