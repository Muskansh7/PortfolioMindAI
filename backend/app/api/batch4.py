from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.domain import AuditEvent, Order, SimulationMonth, SimulationRun
from app.schemas.compliance import (
    ComplianceDecisionResponse,
    RiskAnalysisRequest,
    RiskAnalysisResponse,
    TradeProposal,
)
from app.schemas.execution import OrderCreateRequest, OrderExecutionResponse
from app.schemas.domain import AuditEventResponse, OrderResponse, Page
from app.schemas.simulation import (
    ClientPerformanceResponse,
    SimulationCreateRequest,
    SimulationMonthPage,
    SimulationMonthResponse,
    SimulationResponse,
    WorkflowRequest,
    WorkflowResponse,
)
from app.services.agents import AgentWorkflowService
from app.services.compliance import ComplianceService
from app.services.execution import DuplicateOrderError, ExecutionService, ExecutionValidationError
from app.services.risk import RiskService
from app.services.simulation import SimulationService

router = APIRouter(tags=["batch4"])


@router.post("/clients/{client_id}/compliance/validate", response_model=ComplianceDecisionResponse)
def validate_compliance(
    client_id: int,
    proposal: TradeProposal,
    db: Session = Depends(get_db),
) -> ComplianceDecisionResponse:
    decision = ComplianceService.validate_trade(db, client_id=client_id, proposal=proposal)
    return ComplianceDecisionResponse(
        approved=decision.decision == "approve",
        decision=decision.decision,
        mandate_version=decision.mandate_version,
        reasons=decision.reasons,
        details=decision.details,
        created_at=decision.created_at,
    )


@router.post("/clients/{client_id}/risk/analyze", response_model=RiskAnalysisResponse)
def analyze_risk(
    client_id: int,
    payload: RiskAnalysisRequest,
    db: Session = Depends(get_db),
) -> RiskAnalysisResponse:
    result = RiskService.analyze(
        db,
        client_id=client_id,
        expected_return=payload.expected_return,
        expected_volatility=payload.expected_volatility,
        turnover=payload.turnover,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return result


@router.post("/clients/{client_id}/orders/execute", response_model=OrderExecutionResponse)
def execute_order(
    client_id: int,
    payload: OrderCreateRequest,
    db: Session = Depends(get_db),
) -> OrderExecutionResponse:
    try:
        result = ExecutionService.create_and_execute(
            db,
            client_id=client_id,
            payload=payload,
        )
        return OrderExecutionResponse(**result)
    except DuplicateOrderError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ExecutionValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/clients/{client_id}/orders", response_model=Page[OrderResponse])
def list_client_orders(
    client_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[OrderResponse]:
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.client_id == client_id)
            .order_by(Order.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return Page[OrderResponse](
        items=[OrderResponse.model_validate(order) for order in orders],
        offset=offset,
        limit=limit,
        total=len(orders),
    )


@router.get("/executions", response_model=Page[OrderResponse])
def execution_history(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[OrderResponse]:
    orders = list(
        db.scalars(
            select(Order)
            .order_by(Order.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return Page[OrderResponse](
        items=[OrderResponse.model_validate(order) for order in orders],
        offset=offset,
        limit=limit,
        total=len(orders),
    )


@router.post("/clients/{client_id}/workflow", response_model=WorkflowResponse)
def run_workflow(
    client_id: int,
    payload: WorkflowRequest,
    db: Session = Depends(get_db),
) -> WorkflowResponse:
    state = AgentWorkflowService.run(
        db,
        client_id=client_id,
        mandate_version=payload.mandate_version,
    )
    if state["step_count"] == 0:
        raise HTTPException(status_code=404, detail="Client not found")
    return WorkflowResponse(
        client_id=client_id,
        status="completed",
        step_count=state["step_count"],
        market_summary=state["market_summary"],
        optimization_status=state["optimization_status"],
        risk_status=state["risk_status"],
        compliance_status=state["compliance_status"],
        execution_status=state["execution_status"],
        explanations=state["explanations"],
        execution_results=state.get("execution_results", []),
    )


@router.post("/simulations", response_model=SimulationResponse, status_code=201)
def create_simulation(
    payload: SimulationCreateRequest,
    db: Session = Depends(get_db),
) -> SimulationRun:
    return SimulationService.create_and_run(
        db,
        name=payload.name,
        seed=payload.seed,
        months=payload.months,
        fee_bps=payload.fee_bps,
        slippage_bps=payload.slippage_bps,
        crash_month=payload.crash_month,
        volatility_month=payload.volatility_month,
    )


@router.get("/simulations", response_model=Page[SimulationResponse])
def list_simulations(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[SimulationResponse]:
    runs = list(
        db.scalars(
            select(SimulationRun)
            .order_by(SimulationRun.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return Page[SimulationResponse](
        items=[SimulationResponse.model_validate(run) for run in runs],
        offset=offset,
        limit=limit,
        total=len(runs),
    )


@router.get("/simulations/{run_id}", response_model=SimulationResponse)
def simulation_status(run_id: int, db: Session = Depends(get_db)) -> SimulationRun:
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation not found")
    return run


@router.get("/simulations/{run_id}/months", response_model=SimulationMonthPage)
def simulation_months(
    run_id: int,
    db: Session = Depends(get_db),
) -> SimulationMonthPage:
    if db.get(SimulationRun, run_id) is None:
        raise HTTPException(status_code=404, detail="Simulation not found")
    months = list(
        db.scalars(
            select(SimulationMonth)
            .where(SimulationMonth.run_id == run_id)
            .order_by(SimulationMonth.month_number, SimulationMonth.client_id)
        ).all()
    )
    return SimulationMonthPage(
        items=[
            SimulationMonthResponse.model_validate(month)
            for month in months
        ],
        count=len(months),
    )


@router.get("/clients/{client_id}/performance", response_model=ClientPerformanceResponse)
def client_performance(
    client_id: int,
    db: Session = Depends(get_db),
) -> ClientPerformanceResponse:
    from app.models.domain import Client

    if db.get(Client, client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found")
    months = list(
        db.scalars(
            select(SimulationMonth)
            .where(SimulationMonth.client_id == client_id)
            .order_by(SimulationMonth.month_number)
        ).all()
    )
    return ClientPerformanceResponse(
        client_id=client_id,
        monthly=[
            SimulationMonthResponse.model_validate(month)
            for month in months
        ],
        count=len(months),
    )
