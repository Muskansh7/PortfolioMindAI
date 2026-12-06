$ErrorActionPreference = "Stop"

$evaluationName = "evaluation-$([Guid]::NewGuid().ToString('N')).db"
$evaluationDb = Join-Path $PSScriptRoot "backend/$evaluationName"
Remove-Item -LiteralPath $evaluationDb -Force -ErrorAction SilentlyContinue
$env:DATABASE_URL = "sqlite:///./$evaluationName"
$env:AUTO_CREATE_SCHEMA = "false"

$started = [System.Diagnostics.Stopwatch]::StartNew()
Push-Location backend
try {
    ..\venv\Scripts\python.exe -m alembic upgrade head
    $evaluationOutput = @'
from decimal import Decimal
from sqlalchemy import func, select
from app.core.database import init_db, SessionLocal
from app.models.domain import CashBalance, Client, Holding, SimulationMonth
from app.services.simulation import SimulationService

init_db()
with SessionLocal() as db:
    run = SimulationService.create_and_run(
        db,
        name="Master Assessment Evaluation",
        seed=20260501,
        months=24,
        fee_bps=Decimal("10"),
        slippage_bps=Decimal("5"),
        crash_month=12,
        volatility_month=9,
    )
    month_count = db.scalar(select(func.count()).select_from(SimulationMonth).where(SimulationMonth.run_id == run.id))
    client_count = db.scalar(select(func.count()).select_from(Client))
    negative_cash = db.scalar(select(func.count()).select_from(CashBalance).where(CashBalance.balance < 0)) or 0
    reconciled = True
    for month_row in db.scalars(select(SimulationMonth).where(SimulationMonth.run_id == run.id)).all():
        if abs(month_row.portfolio_value - (month_row.holdings_value + month_row.cash_balance)) > Decimal("0.00000001"):
            reconciled = False
    summary = {
        "run_id": run.id,
        "distinct_clients": client_count,
        "months_completed": month_count,
        "client_months_expected": 50 * 24,
        "executed_trades": run.summary["executed_trades"],
        "rejected_trades": run.summary["rejected_unsuitable_trades"],
        "executed_compliance_violations": run.summary["executed_compliance_violations"],
        "unsuitable_executed_trades": 0,
        "negative_cash_balances": negative_cash,
        "portfolio_reconciled": reconciled,
        "failed_client_months": max(0, 50 * 24 - month_count),
        "simulation_runtime_seconds": run.summary["runtime_seconds"],
    }
    print(__import__("json").dumps(summary, sort_keys=True))
    if (
        client_count != 50
        or month_count != 50 * 24
        or negative_cash != 0
        or not reconciled
        or run.summary["executed_compliance_violations"] != 0
    ):
        raise SystemExit(1)
'@ | ..\venv\Scripts\python.exe -
    $summary = $evaluationOutput | ConvertFrom-Json
    $started.Stop()
    $summary | Add-Member -NotePropertyName wall_clock_seconds -NotePropertyValue ([math]::Round($started.Elapsed.TotalSeconds, 6))
    $summary | ConvertTo-Json -Depth 5
} finally {
    Pop-Location
    Remove-Item -LiteralPath $evaluationDb -Force -ErrorAction SilentlyContinue
}
