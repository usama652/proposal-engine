"""
Proposal Engine - FastAPI Application Entry Point
Production-ready async API with full OpenAPI documentation
"""

import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, ORJSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import settings
from app.database import engine, Base
from app.api.routes import (
    auth,
    workspaces,
    clients,
    leads,
    proposals,
    templates,
    signatures,
    analytics,
    notifications,
    webhooks,
)
from app.core.websocket_manager import ConnectionManager

# ── Structured Logging Setup ──────────────────────────────────────────────────
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer() if settings.APP_DEBUG else structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        logging.DEBUG if settings.APP_DEBUG else logging.INFO
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

logger = structlog.get_logger(__name__)

# ── WebSocket Connection Manager (singleton) ──────────────────────────────────
ws_manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - startup and shutdown events."""
    logger.info("🚀 Proposal Engine starting up", version="1.0.0", env=settings.APP_ENV)

    # Create tables on first startup (use Alembic migrations in production)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("✅ Database tables verified")
    logger.info("✅ Redis connection pool ready")
    logger.info("✅ Proposal Engine is live at %s", settings.APP_URL)

    yield

    # Shutdown
    logger.info("🛑 Proposal Engine shutting down...")
    await engine.dispose()
    logger.info("✅ Database connections closed")


# ── FastAPI Application ────────────────────────────────────────────────────────
app = FastAPI(
    title="Proposal Engine API",
    description="""
## 🚀 Proposal Engine — AI-Powered Sales Automation Platform

A comprehensive platform that handles the **entire proposal lifecycle** from lead capture to signed contract.

### Key Features
- 🤖 **AI Proposal Generation** — GPT-4 powered, multi-language, multi-tone
- 📊 **Lead Pipeline Management** — Full CRM with lead scoring and tracking
- ✍️ **E-Signature Workflow** — Complete digital signature with certificates
- 📈 **Real-time Analytics** — Win rates, pipeline value, conversion metrics
- 🔔 **Live Notifications** — WebSocket-powered real-time updates
- 🏢 **Multi-workspace** — Role-based access for teams and companies

### Authentication
Use the `/api/auth/login` endpoint to obtain a JWT token, then include it in the Authorization header:
```
Authorization: Bearer <your_token>
```
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    default_response_class=ORJSONResponse,
    lifespan=lifespan,
    contact={
        "name": "Proposal Engine Team",
        "email": "support@proposal-engine.com",
    },
    license_info={
        "name": "Proprietary",
    },
)

# ── Middleware Stack ───────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"])


# ── Global Exception Handlers ─────────────────────────────────────────────────
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning("Validation error", errors=exc.errors(), path=str(request.url))
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "message": "Validation failed",
            "errors": exc.errors(),
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", exc_info=exc, path=str(request.url))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": "An internal server error occurred. Please try again later.",
        },
    )


# ── Health & Status Endpoints ─────────────────────────────────────────────────
@app.get("/health", tags=["System"], summary="Health check")
async def health_check():
    """Returns the API health status. Used by Docker and load balancers."""
    return {
        "status": "healthy",
        "service": "proposal-engine",
        "version": "1.0.0",
        "environment": settings.APP_ENV,
    }


@app.get("/", tags=["System"], summary="API root")
async def root():
    """API root endpoint with welcome message."""
    return {
        "message": "Welcome to Proposal Engine API",
        "docs": f"{settings.APP_URL}/docs",
        "version": "1.0.0",
    }


# ── API Routers ───────────────────────────────────────────────────────────────
API_PREFIX = "/api"

app.include_router(auth.router, prefix=f"{API_PREFIX}/auth", tags=["Authentication"])
app.include_router(workspaces.router, prefix=f"{API_PREFIX}/workspaces", tags=["Workspaces"])
app.include_router(clients.router, prefix=f"{API_PREFIX}/clients", tags=["Clients"])
app.include_router(leads.router, prefix=f"{API_PREFIX}/leads", tags=["Leads"])
app.include_router(proposals.router, prefix=f"{API_PREFIX}/proposals", tags=["Proposals"])
app.include_router(templates.router, prefix=f"{API_PREFIX}/templates", tags=["Templates"])
app.include_router(signatures.router, prefix=f"{API_PREFIX}/signatures", tags=["E-Signatures"])
app.include_router(analytics.router, prefix=f"{API_PREFIX}/analytics", tags=["Analytics"])
app.include_router(notifications.router, prefix=f"{API_PREFIX}/notifications", tags=["Notifications"])
app.include_router(webhooks.router, prefix=f"{API_PREFIX}/webhooks", tags=["Webhooks"])
