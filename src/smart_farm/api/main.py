"""Smart Farm REST API entry point."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from smart_farm.api.exception_handlers import register_exception_handlers
from smart_farm.api.routers.cows import router as cows_router
from smart_farm.api.routers.dashboard import router as dashboard_router
from smart_farm.api.routers.health import router as health_router
from smart_farm.api.routers.measurements import router as measurements_router
from smart_farm.api.routers.reporting import router as reporting_router
from smart_farm.api.routers.sensors import router as sensors_router
from smart_farm.core.config import get_application_settings

settings = get_application_settings()

app = FastAPI(
    title=settings.app_name,
    description="Cattle sensor ingestion and reporting API.",
    version="0.1.0",
)


@app.get("/health/live", tags=["Health"])
def liveness() -> dict[str, str]:
    """Return application liveness status."""
    return {"status": "healthy"}


register_exception_handlers(app)

app.include_router(cows_router)

app.include_router(sensors_router)

app.include_router(measurements_router)

app.include_router(health_router)
app.include_router(reporting_router)

app.include_router(dashboard_router)

app.mount(
    "/static",
    StaticFiles(directory=Path(__file__).resolve().parent / "static"),
    name="dashboard-static",
)
