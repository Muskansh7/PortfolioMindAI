import random
from decimal import Decimal

from sqlalchemy import select

from app.core.database import Base, SessionLocal, engine
from app.models.domain import Asset, AssetClass, CashBalance, Client, InvestmentMandate, RiskProfile, utc_now

FIRST_NAMES = [
    "Avery", "Jordan", "Morgan", "Riley", "Casey", "Taylor", "Quinn", "Parker", "Reese", "Cameron",
]
LAST_NAMES = [
    "Bennett", "Foster", "Hayes", "Morgan", "Parker", "Reed", "Sullivan", "Turner", "Warren", "Young",
]
ASSETS = [
    ("SYN001", "Northstar Systems", AssetClass.EQUITY, "Technology"),
    ("SYN002", "Cedar Health Group", AssetClass.EQUITY, "Healthcare"),
    ("SYN003", "Meridian Consumer", AssetClass.EQUITY, "Consumer Staples"),
    ("SYN004", "Harbor Industrial Works", AssetClass.EQUITY, "Industrials"),
    ("SYN005", "Summit Energy Partners", AssetClass.EQUITY, "Energy"),
    ("SYN006", "Bluewater Financial", AssetClass.EQUITY, "Financials"),
    ("SYN007", "Orchard Retail Group", AssetClass.EQUITY, "Consumer Discretionary"),
    ("SYN008", "Granite Materials", AssetClass.EQUITY, "Materials"),
    ("SYN009", "Evergreen Utilities", AssetClass.EQUITY, "Utilities"),
    ("SYN010", "Pioneer Communications", AssetClass.EQUITY, "Communication Services"),
    ("SYN011", "Atlas Broad Market Fund", AssetClass.EQUITY, "Diversified"),
    ("SYN012", "Horizon International Fund", AssetClass.EQUITY, "International"),
    ("SYN013", "Federal Note Basket", AssetClass.FIXED_INCOME, "Government"),
    ("SYN014", "Municipal Income Basket", AssetClass.FIXED_INCOME, "Municipal"),
    ("SYN015", "Investment Grade Basket", AssetClass.FIXED_INCOME, "Corporate"),
    ("SYN016", "Short Duration Basket", AssetClass.FIXED_INCOME, "Government"),
    ("SYN017", "Inflation Linked Basket", AssetClass.FIXED_INCOME, "Government"),
    ("SYN018", "Global Bond Basket", AssetClass.FIXED_INCOME, "International"),
    ("SYN019", "Treasury Cash Reserve", AssetClass.CASH, "Cash"),
    ("SYN020", "Short Term Deposit Basket", AssetClass.CASH, "Cash"),
    ("SYN021", "Broad Commodity Basket", AssetClass.COMMODITY, "Diversified"),
    ("SYN022", "Industrial Metals Basket", AssetClass.COMMODITY, "Metals"),
    ("SYN023", "Regional Property Basket", AssetClass.REAL_ESTATE, "Real Estate"),
    ("SYN024", "Global Infrastructure Basket", AssetClass.REAL_ESTATE, "Infrastructure"),
]
RISK_PROFILES = list(RiskProfile)
CURRENCIES = ["USD", "EUR", "GBP", "CAD", "AUD", "CHF"]


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as db:
        existing_assets = set(db.scalars(select(Asset.symbol)).all())
        for symbol, name, asset_class, sector in ASSETS:
            if symbol not in existing_assets:
                db.add(
                    Asset(
                        symbol=symbol,
                        name=name,
                        asset_class=asset_class,
                        sector=sector,
                        issuer=f"Synthetic Issuer {symbol}",
                        currency="USD",
                        is_active=True,
                        current_price=Decimal("0"),
                    )
                )

        for index in range(50):
            number = index + 1
            email = f"client{number:03d}@example.com"
            client = db.scalar(select(Client).where(Client.email == email))
            if client is None:
                capital_rng = random.Random(20260501 + index)
                client = Client(
                    name=f"{FIRST_NAMES[index % len(FIRST_NAMES)]} "
                    f"{LAST_NAMES[(index // len(FIRST_NAMES) + index) % len(LAST_NAMES)]} {number:03d}",
                    email=email,
                    initial_capital=Decimal(
                        capital_rng.randrange(25_000, 2_500_001)
                    ).quantize(Decimal("0.01")),
                    currency=CURRENCIES[index % len(CURRENCIES)],
                )
                db.add(client)
                db.flush()
            if not client.mandates:
                minimum_equity = Decimal("0.10") + Decimal(index % 20) / Decimal("100")
                maximum_equity = min(minimum_equity + Decimal("0.35"), Decimal("0.90"))
                client.mandates.append(
                    InvestmentMandate(
                        version=1,
                        risk_profile=RISK_PROFILES[index % len(RISK_PROFILES)],
                        investment_objective=(
                            f"Long-term diversified portfolio objective for client {number:03d}"
                        ),
                        investment_horizon_months=24 + (index % 10) * 12,
                        minimum_equity=minimum_equity,
                        maximum_equity=maximum_equity,
                        maximum_single_asset_weight=Decimal("0.05") + Decimal(index % 6) / Decimal("100"),
                        maximum_sector_weight=Decimal("0.25") + Decimal(index % 5) / Decimal("100"),
                        maximum_drawdown_limit=Decimal("0.10") + Decimal(index % 6) / Decimal("100"),
                        liquidity_requirement=Decimal("0.02") + Decimal(index % 5) / Decimal("100"),
                        permitted_asset_classes=[
                            AssetClass.EQUITY,
                            AssetClass.FIXED_INCOME,
                            AssetClass.CASH,
                        ],
                        restricted_assets=[
                            ASSETS[(index + 3) % len(ASSETS)][0]
                        ] if index % 10 == 0 else (
                            []
                        ),
                        effective_at=utc_now(),
                    )
                )
            existing_cash = db.scalar(
                select(CashBalance).where(
                    CashBalance.client_id == client.id,
                    CashBalance.currency == client.currency,
                )
            )
            if existing_cash is None:
                db.add(
                    CashBalance(
                        client_id=client.id,
                        currency=client.currency,
                        balance=client.initial_capital,
                    )
                )


if __name__ == "__main__":
    seed_database()
    print("Seeded 50 synthetic clients and a 24-asset synthetic universe.")
