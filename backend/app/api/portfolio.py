from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.domain import PortfolioResponse
from app.services.portfolio import PortfolioService

router = APIRouter(prefix="/clients", tags=["portfolio"])


@router.get("/{client_id}/portfolio", response_model=PortfolioResponse)
def get_portfolio(client_id: int, db: Session = Depends(get_db)) -> PortfolioResponse:
    portfolio = PortfolioService.get(db, client_id)
    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client not found",
        )
    return portfolio
