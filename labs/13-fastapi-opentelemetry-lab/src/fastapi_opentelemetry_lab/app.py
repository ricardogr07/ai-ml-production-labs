"""FastAPI service with OpenTelemetry instrumentation."""

from __future__ import annotations

import uuid
from collections.abc import Callable

import structlog
from fastapi import FastAPI, Request, Response
from opentelemetry import metrics, trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from fastapi_opentelemetry_lab import service
from fastapi_opentelemetry_lab.config import settings
from fastapi_opentelemetry_lab.schemas import WorkResponse
from fastapi_opentelemetry_lab.telemetry import configure_telemetry
from production_labs_shared.health import HealthResponse
from production_labs_shared.logging import configure_logging

configure_logging(settings.log_level)
configure_telemetry(settings.service_name)

app = FastAPI(title=settings.service_name, version=settings.service_version)
FastAPIInstrumentor.instrument_app(app)

tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)
request_counter = meter.create_counter("http_requests_total", description="Total HTTP requests")
logger = structlog.get_logger()


@app.middleware("http")
async def request_id_middleware(request: Request, call_next: Callable) -> Response:
    """Bind the request ID into structlog context, so every log line within
    this request and the response header carry the same correlation ID."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    logger.info("request_received", path=request.url.path)
    response: Response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    request_counter.add(1, {"route": "/health"})
    return HealthResponse(service=settings.service_name, version=settings.service_version)


@app.get("/work", response_model=WorkResponse)
def do_work() -> WorkResponse:
    with tracer.start_as_current_span("do_work"):
        request_counter.add(1, {"route": "/work"})
        return service.do_work()
