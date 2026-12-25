from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import (
    applications,
    auth_router,
    candidates,
    gdpr,
    interviews,
    jobs,
    matching_router,
)
from .seed import seed_all


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if get_settings().seed_demo_data:
        db = SessionLocal()
        try:
            seed_all(db)
        finally:
            db.close()
    yield


settings = get_settings()
app = FastAPI(title="TalentTrack", version="0.1.0", lifespan=lifespan)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
if not origins:
    raise RuntimeError("TALENT_CORS_ORIGINS must list at least one origin")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router.router)
app.include_router(jobs.router)
app.include_router(candidates.router)
app.include_router(applications.router)
app.include_router(matching_router.router)
app.include_router(interviews.router)
app.include_router(gdpr.router)


@app.get("/api/health")
def health():
    return {"ok": True, "service": "TalentTrack"}
