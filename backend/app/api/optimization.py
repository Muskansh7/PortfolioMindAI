from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.engine.calculations import InsufficientObservationsError, MarketDataError
from app.engine.optimization import (
    AllocationValidationError,
    InfeasibleConstraintError,
    SolverFailureError,
)
from app.schemas.optimization import OptimizationRecommendationResponse, OptimizationRequest
from app.services.optimization import (
    OptimizationRecommendationService,
    OptimizationValidationError,
)

router = APIRouter(prefix="/clients", tags=["optimization"])


@router.post(
    "/{client_id}/optimization/recommendation",
    response_model=OptimizationRecommendationResponse,
)
def recommend_optimization(
    client_id: int,
    payload: OptimizationRequest,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return OptimizationRecommendationService.recommend(
            db,
            client_id=client_id,
            payload=payload,
        )
    except OptimizationValidationError as error:
        if str(error) == "Client not found":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(error),
            ) from error
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error
    except (MarketDataError, InsufficientObservationsError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Market data validation failed: {error}",
        ) from error
    except InfeasibleConstraintError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Infeasible optimization constraints: {error}",
        ) from error
    except SolverFailureError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Optimization solver failure: {error}",
        ) from error
    except AllocationValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Final allocation validation failed: {error}",
        ) from error
