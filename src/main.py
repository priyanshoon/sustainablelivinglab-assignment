from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.config import settings
from src.db import Base, engine
from src.routes.attendance import router as attendance_router
from src.routes.auth import router as auth_router
from src.routes.batches import router as batches_router
from src.routes.institutions import programme_router, router as institutions_router
from src.routes.monitoring import router as monitoring_router
from src.routes.sessions import router as sessions_router

@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth_router)
app.include_router(batches_router)
app.include_router(institutions_router)
app.include_router(programme_router)
app.include_router(sessions_router)
app.include_router(attendance_router)
app.include_router(monitoring_router)
