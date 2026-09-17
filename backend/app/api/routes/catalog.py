from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.catalog import CatalogStatusResponse
from app.services.catalog import catalog_service

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/status", response_model=CatalogStatusResponse)
def status(db: Annotated[Session, Depends(get_db)]) -> CatalogStatusResponse:
    value = catalog_service.status(db)
    return CatalogStatusResponse(
        total_tracks=value.total_tracks,
        languages=value.languages,
        feature_sources=value.feature_sources,
        using_full_catalog=value.using_full_catalog,
    )
