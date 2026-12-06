import time
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog.contextvars
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from app.api.routes import audit, auth, claims, documents, evaluations, policies, review, workflows
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging, get_logger
from app.core.metrics import HTTP_REQUEST_LATENCY, HTTP_REQUESTS
from app.core.rate_limit import InMemoryRateLimitMiddleware
from app.db.seed import create_tables, seed_demo_data
from app.db.session import SessionLocal
from app.schemas.common import HealthResponse

settings = get_settings()
configure_logging()
logger = get_logger("careflow.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production_posture()
    if settings.auto_create_tables:
        create_tables()
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_demo_data(db, settings)
    logger.info("careflow_started", environment=settings.environment)
    yield
    logger.info("careflow_stopped")


app = FastAPI(
    title="CareFlow Agent API",
    version="1.0.0",
    description=(
        "Production-style healthcare operations multi-agent workflow platform "
        "using synthetic data only."
    ),
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url=None,
    openapi_url="/openapi.json" if not settings.is_production else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    InMemoryRateLimitMiddleware,
    requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window_seconds,
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or f"req_{uuid4().hex[:20]}"
    structlog.contextvars.bind_contextvars(
        request_id=request_id, path=request.url.path, method=request.method
    )
    started = time.perf_counter()
    try:
        response = await call_next(request)
    finally:
        structlog.contextvars.clear_contextvars()
    duration = time.perf_counter() - started
    route = request.scope.get("route")
    path_template = route.path if route is not None else request.url.path
    HTTP_REQUESTS.labels(
        method=request.method, path=path_template, status=str(response.status_code)
    ).inc()
    HTTP_REQUEST_LATENCY.labels(method=request.method, path=path_template).observe(duration)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message,
            "details": exc.details,
            "request_id": request.headers.get("X-Request-ID"),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "code": "request_validation_error",
            "message": "Request validation failed",
            "details": {"errors": exc.errors()},
            "request_id": request.headers.get("X-Request-ID"),
        },
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_api_error", error=str(exc))
    return JSONResponse(
        status_code=500,
        content={
            "code": "internal_server_error",
            "message": "An internal error occurred",
            "details": {},
            "request_id": request.headers.get("X-Request-ID"),
        },
    )


@app.get("/health/live", response_model=HealthResponse)
def live() -> HealthResponse:
    return HealthResponse(status="ok", version=app.version, environment=settings.environment)


@app.get("/health/ready", response_model=HealthResponse)
def ready() -> HealthResponse:
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return HealthResponse(status="ready", version=app.version, environment=settings.environment)


@app.get("/metrics")
def metrics() -> Response:
    if not settings.metrics_enabled:
        raise AppError(404, "not_found", "Metrics are disabled")
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(workflows.router, prefix=settings.api_prefix)
app.include_router(documents.router, prefix=settings.api_prefix)
app.include_router(claims.router, prefix=settings.api_prefix)
app.include_router(policies.router, prefix=settings.api_prefix)
app.include_router(audit.router, prefix=settings.api_prefix)
app.include_router(evaluations.router, prefix=settings.api_prefix)
app.include_router(review.router, prefix=settings.api_prefix)
