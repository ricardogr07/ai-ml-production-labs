"""Pure business logic for the lab, no FastAPI or OpenTelemetry concerns."""

from __future__ import annotations

from fastapi_opentelemetry_lab.schemas import WorkResponse


def do_work() -> WorkResponse:
    return WorkResponse(result="done")
