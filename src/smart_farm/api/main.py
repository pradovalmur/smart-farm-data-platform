"""Smart Farm REST API entry point."""

from fastapi import FastAPI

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
