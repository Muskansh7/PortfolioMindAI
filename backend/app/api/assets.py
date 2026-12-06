from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.domain import Asset
from app.schemas.domain import AssetCreate, AssetResponse, Page
from app.services.assets import AssetService, DuplicateAssetSymbolError

router = APIRouter(prefix="/assets", tags=["assets"])


@router.get("", response_model=Page[AssetResponse])
def list_assets(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    active_only: bool = True,
    db: Session = Depends(get_db),
) -> Page[AssetResponse]:
    assets, total = AssetService.list(
        db, offset=offset, limit=limit, active_only=active_only
    )
    return Page[AssetResponse](
        items=[AssetResponse.model_validate(asset) for asset in assets],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, db: Session = Depends(get_db)) -> Asset:
    try:
        return AssetService.create(db, payload)
    except DuplicateAssetSymbolError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An asset with this symbol already exists",
        ) from error
