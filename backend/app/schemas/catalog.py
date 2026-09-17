from pydantic import BaseModel


class CatalogStatusResponse(BaseModel):
    total_tracks: int
    languages: dict[str, int]
    feature_sources: dict[str, int]
    using_full_catalog: bool
