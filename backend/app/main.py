"""
HealthSync FastAPI Application Core Entrypoint
Initializes FastAPI, CORS middleware, API routers, database lifecycle, and OpenAPI documentation.
"""

import sys
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

# Ensure backend root is on sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.config import settings
from app.routers import auth_router, report_router, triage_router, doctor_router, account_router, linking_router, admin_router
from database.connection import init_db

# Ensure tables and safe column migrations are initialized immediately
init_db()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle manager: runs database schema verification on startup."""
    print("HealthSync Backend starting up...")
    print(f"Environment: {settings.ENVIRONMENT} | Debug: {settings.DEBUG}")
    init_db()
    print("Database schema verified and ready.")
    yield
    print("HealthSync Backend shutting down cleanly.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "HealthSync is an AI-powered Personal Health Record (PHR) ecosystem that converts "
        "unstructured laboratory reports into a normalized, queryable longitudinal health database. "
        "Engineered for Pakistan's diagnostic landscape (SDS Phase II)."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# CORS Middleware setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(auth_router.router)
app.include_router(linking_router.router)
app.include_router(report_router.router)
app.include_router(triage_router.router)
app.include_router(doctor_router.router)
app.include_router(account_router.router)
app.include_router(admin_router.router)


@app.get("/", include_in_schema=False)
async def root():
    """Redirects base path to interactive OpenAPI documentation."""
    return RedirectResponse(url="/docs")


@app.get(
    "/health",
    tags=["System Health"],
    status_code=status.HTTP_200_OK,
    summary="Health Check & System Diagnostics"
)
async def health_check():
    """Returns runtime health status and configuration attributes."""
    from app.services.ocr_service import get_gemini_diagnostics

    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database": "connected",
        "vision_ai": get_gemini_diagnostics(),
        "security": {
            "algorithm": settings.ALGORITHM,
            "access_token_lifespan_minutes": settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            "qr_token_lifespan_hours": settings.QR_TOKEN_EXPIRE_HOURS
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
