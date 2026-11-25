from fastapi import FastAPI

app = FastAPI(
    title="Smart Farm Data Platform",
    description="Cattle sensor ingestion and reporting API.",
    version="0.1.0",
)


@app.get("/health/live", tags=["Health"])
def liveness() -> dict[str, str]:
    return {"status": "healthy"}
