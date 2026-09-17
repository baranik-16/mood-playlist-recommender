from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, catalog, feedback, health, history, journey, models, moods, personalization, recommendations, spotify, users
from app.core.config import settings
from app.db.session import Base, SessionLocal, engine
from app.services.catalog import catalog_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Convenient for local development. Production will use Alembic migrations.
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        catalog_service.ensure_seeded(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.5.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router, prefix=settings.api_v1_prefix)
app.include_router(users.router, prefix=settings.api_v1_prefix)
app.include_router(moods.router, prefix=settings.api_v1_prefix)
app.include_router(models.router, prefix=settings.api_v1_prefix)
app.include_router(catalog.router, prefix=settings.api_v1_prefix)
app.include_router(recommendations.router, prefix=settings.api_v1_prefix)
app.include_router(personalization.router, prefix=settings.api_v1_prefix)
app.include_router(journey.router, prefix=settings.api_v1_prefix)
app.include_router(history.router, prefix=settings.api_v1_prefix)
app.include_router(feedback.router, prefix=settings.api_v1_prefix)
app.include_router(spotify.router, prefix=settings.api_v1_prefix)
