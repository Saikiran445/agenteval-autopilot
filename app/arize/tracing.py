"""Tracing adapter for Arize Phoenix.

When PHOENIX_BASE_URL is configured, this module sets up OpenTelemetry with
the OpenInference Google GenAI instrumentor and exports spans to Phoenix.
Otherwise it provides a no-op context manager for offline use.
"""

import logging
from contextlib import contextmanager
from typing import Iterator

logger = logging.getLogger(__name__)

_tracer_initialized = False


def init_tracing(phoenix_base_url: str, project_name: str = "agenteval-autopilot") -> bool:
    """Initialize OpenTelemetry tracing with Phoenix as the collector."""
    global _tracer_initialized
    if _tracer_initialized:
        return True
    if not phoenix_base_url:
        logger.info("Phoenix tracing disabled (no PHOENIX_BASE_URL).")
        return False

    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        resource = Resource.create({"service.name": project_name})
        provider = TracerProvider(resource=resource)

        endpoint = phoenix_base_url.rstrip("/") + "/v1/traces"
        exporter = OTLPSpanExporter(endpoint=endpoint)
        provider.add_span_processor(SimpleSpanProcessor(exporter))

        trace.set_tracer_provider(provider)

        # Instrument Google GenAI if available
        try:
            from openinference.instrumentation.google_genai import GoogleGenAIInstrumentor
            GoogleGenAIInstrumentor().instrument(tracer_provider=provider)
            logger.info("OpenInference Google GenAI instrumentation enabled.")
        except ImportError:
            logger.warning("openinference-instrumentation-google-genai not installed.")
        except Exception as e:
            logger.warning("GenAI instrumentation failed: %s", e)

        _tracer_initialized = True
        logger.info("Phoenix tracing initialized → %s", endpoint)
        return True

    except ImportError as e:
        logger.warning("OpenTelemetry dependencies missing: %s", e)
        return False
    except Exception as e:
        logger.error("Failed to initialize tracing: %s", e)
        return False


@contextmanager
def traced_operation(name: str) -> Iterator[None]:
    """Context manager that creates a span if tracing is initialized."""
    if _tracer_initialized:
        try:
            from opentelemetry import trace
            tracer = trace.get_tracer("agenteval-autopilot")
            with tracer.start_as_current_span(name):
                yield
        except Exception:
            yield
    else:
        yield
