# Lab 13: Architecture

## Component diagram

```mermaid
graph TD
    Settings["Settings\n(BaseLabSettings)"]
    App["app.py\n(FastAPI: /health, /work)"]
    Middleware["request_id_middleware\n(uuid4 + structlog contextvars)"]
    Service["service.py\n(do_work)"]
    Telemetry["telemetry.py\n(configure_telemetry)"]
    Tracer["TracerProvider\n(BatchSpanProcessor)"]
    Meter["MeterProvider\n(PeriodicExportingMetricReader)"]
    SpanExporter["ConsoleSpanExporter\n(local) / OTLP (prod)"]
    MetricExporter["ConsoleMetricExporter\n(local) / OTLP (prod)"]
    Logger["structlog\n(JSON, request_id bound)"]

    Settings --> App
    Settings --> Telemetry
    App --> Middleware
    App --> Service
    App --> Telemetry
    Telemetry --> Tracer
    Telemetry --> Meter
    Tracer --> SpanExporter
    Meter --> MetricExporter
    Middleware --> Logger
    App --> Logger
```

## Request flow

```mermaid
sequenceDiagram
    participant C as Client
    participant M as request_id_middleware
    participant A as app.py
    participant S as service.py
    participant T as OTel SDK

    C->>M: HTTP request
    M->>M: generate request_id (uuid4)
    M->>M: bind request_id into structlog contextvars
    M->>A: call_next(request)
    A->>T: start_as_current_span("do_work")
    A->>S: service.do_work()
    S-->>A: WorkResponse(result="done")
    A->>T: request_counter.add(1, route label)
    A-->>M: response
    M->>M: set X-Request-ID header
    M-->>C: 200 + X-Request-ID
    T-->>T: span exported (console locally, OTLP in prod)
    Note over A,T: Every log line emitted during the request carries the same request_id as the response header
```

## Design notes

**Request ID correlates logs, not traces**

The middleware generates one `request_id` per request and binds it into
`structlog.contextvars`, so every structured log line emitted while handling
that request carries it, and the response header exposes the same value to
the caller. This is deliberately separate from the OTel trace ID: a trace ID
identifies a span tree for correlation across services via context
propagation, while `request_id` is a human-friendly token a caller can quote
back when reporting an issue, without needing to parse a trace context header.
Cross-referencing the two (trace ID in a log line) is the natural next step
once a collector is in place, not implemented here.

**Why OpenTelemetry over hand-rolled metrics or logging decorators**

A `prometheus_client` counter or a custom logging decorator would work, but
would not produce a distributed trace. OpenTelemetry's FastAPI instrumentor
auto-creates a span per request with path, method, and status code attached,
for the cost of one `instrument_app(app)` call. Hand-rolling that span
creation at every route would duplicate the instrumentor's work with none of
its depth.

**Why console exporters locally, OTLP/Azure Monitor in production**

`ConsoleSpanExporter` and `ConsoleMetricExporter` need no collector, no
network, and no Azure account: `uvicorn --reload` alone shows every span and
metric on stdout, which is what local development needs. Production would
swap these for `opentelemetry-exporter-otlp` (already a dependency, unused
locally) pointed at an OTLP collector, or `azure-monitor-opentelemetry` for
Application Insights, via `OTEL_EXPORTER_OTLP_ENDPOINT` from
`BaseLabSettings`. The swap is an exporter construction change in
`telemetry.py`, not a change to any route or the service layer: the
instrumentation boundary is the SDK, not the exporter.

**No sampling configuration**

Every span is exported (the SDK default, `AlwaysOn` sampler). Fine for a lab
with trivial local traffic. A production deployment would configure
`TraceIdRatioBased` sampling to bound collector cost under real load; that is
a one-line change to `TracerProvider` construction in `telemetry.py`; it does
not touch how spans are created.

**service.py has no HTTP or OTel imports**

`do_work()` returns a `WorkResponse` and knows nothing about FastAPI, request
IDs, or spans. The route in `app.py` owns the span and the counter increment;
`service.py` stays testable with a plain function call and no `TestClient`,
mirroring the split in [Lab 10](../../10-mlflow-classifier-api/docs/architecture.md).

**10-second metric export interval**

`PeriodicExportingMetricReader` flushes every 10 seconds rather than per
request, trading real-time console output for readability: a request-per-line
metrics stream would be unreadable at even light load. Traces still export
per span via `BatchSpanProcessor`, since that's the unit a human inspects.
