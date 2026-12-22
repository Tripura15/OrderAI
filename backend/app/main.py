from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import router as api_router
from backend.app.core.config import settings
from backend.app.database.session import Base, engine, ensure_schema_columns


def create_app() -> FastAPI:
    app = FastAPI(
        title="OrderAI — Smart B2B Order Intake Assistant",
        description="Capture. Validate. Confirm.",
        version="1.0.0",
    )

    origins = [
        o.strip() for o in settings.allowed_origins.split(",") if o.strip()
    ]
    # Include local dev origins and placeholder for deployed Vercel frontend
    default_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://your-vercel-app.vercel.app",  # Replace with your actual deployed Vercel URL
    ]
    for origin in default_origins:
        if origin not in origins:
            origins.append(origin)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    Base.metadata.create_all(bind=engine)
    ensure_schema_columns()
    app.include_router(api_router)
    return app


app = create_app()
