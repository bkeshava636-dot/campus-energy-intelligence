from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import Base, SessionLocal, engine
from app.routers import analytics, demo, ingest, timetable, twin
from app.seed import seed_defaults


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="URJASETU – Campus Energy Intelligence API",
    version="0.2.0",
    description="Intelligent Energy Management for Smart Campuses: NILM, Classroom Timetable Waste Detection, Forecasting, and Solar-Aware Optimisation.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router)
app.include_router(analytics.router)
app.include_router(twin.router)
app.include_router(timetable.router)
app.include_router(demo.router)


@app.get("/health")
def health():
    return {"status": "ok"}
