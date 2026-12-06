from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.domain import Asset
from app.schemas.domain import AssetCreate
from app.services.audit import AuditEventService


class DuplicateAssetSymbolError(Exception):
    pass


class AssetService:
    @staticmethod
    def create(db: Session, payload: AssetCreate) -> Asset:
        asset = Asset(
            **payload.model_dump(),
            price_updated_at=(
                datetime.now(timezone.utc) if payload.current_price > 0 else None
            ),
        )
        try:
            db.add(asset)
            db.flush()
            AuditEventService.record(
                db,
                event_type="asset.created",
                actor="api",
                entity_type="asset",
                entity_id=asset.id,
                details={"symbol": asset.symbol, "asset_class": payload.asset_class},
            )
            db.commit()
        except IntegrityError as error:
            db.rollback()
            exists = db.scalar(select(Asset.id).where(Asset.symbol == payload.symbol))
            if exists is not None:
                raise DuplicateAssetSymbolError(payload.symbol) from error
            raise
        return asset

    @staticmethod
    def list(db: Session, *, offset: int, limit: int, active_only: bool) -> tuple[list[Asset], int]:
        statement = select(Asset)
        count_statement = select(func.count()).select_from(Asset)
        if active_only:
            statement = statement.where(Asset.is_active.is_(True))
            count_statement = count_statement.where(Asset.is_active.is_(True))
        assets = list(db.scalars(statement.order_by(Asset.symbol).offset(offset).limit(limit)).all())
        total = db.scalar(count_statement) or 0
        return assets, total
