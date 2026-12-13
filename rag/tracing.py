"""Sends traces to Jaeger when OTEL_EXPORTER_OTLP_ENDPOINT is set (see k8s/config.yaml).

Without it nothing is exported, so local runs and tests need no Jaeger.
The exporter reads the standard OTEL_* environment variables: the endpoint, the
service name, and OTEL_RESOURCE_ATTRIBUTES, which adds the pod name to every span.
"""

import os

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


def setup_tracing(app: FastAPI) -> None:
    if not os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return

    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)

    # One span per request. Reads the traceparent header, so it joins the gateway's trace.
    # Health checks and the low-level send/receive spans are only noise.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health", exclude_spans=["receive", "send"])
