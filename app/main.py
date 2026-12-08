from fastapi import FastAPI

from app.api import health


def create_app() -> FastAPI:
    app = FastAPI(
        title="Price Tracker API",
        version="0.1.0",
        description="Track product prices over time and get alerted when they drop below a target.",
    )
    app.include_router(health.router)
    return app


app = create_app()
