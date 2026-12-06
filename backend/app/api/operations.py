from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.domain import AuditEvent, Order
from app.schemas.domain import (
    AuditEventResponse,
    DashboardSummary,
    OrderResponse,
    Page,
)
from app.services.queries import QueryService

router = APIRouter(tags=["operations"])


@router.get("/orders", response_model=Page[OrderResponse])
def list_orders(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    client_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> Page[OrderResponse]:
    orders, total = QueryService.list_orders(
        db, offset=offset, limit=limit, client_id=client_id
    )
    return Page[OrderResponse](
        items=[OrderResponse.model_validate(order) for order in orders],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/audit", response_model=Page[AuditEventResponse])
def list_audit_events(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    client_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> Page[AuditEventResponse]:
    events, total = QueryService.list_audit_events(
        db, offset=offset, limit=limit, client_id=client_id
    )
    return Page[AuditEventResponse](
        items=[AuditEventResponse.model_validate(event) for event in events],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummary:
    return QueryService.dashboard(db)
