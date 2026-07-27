from fastapi import FastAPI

from routers.health import router as health_router
from routers.metadata import router as metadata_router
from utils.config import settings
from utils.logger import logger

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
)


@app.get("/", tags=["Root"])
def root():
    logger.info("Root endpoint called")
    return {
        "message": f"Welcome to {settings.app_name}",
        "version": settings.app_version,
    }


app.include_router(health_router)
app.include_router(metadata_router)
