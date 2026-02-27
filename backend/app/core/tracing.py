"""
OpenTelemetry Tracing + Structured Logging Setup.

Configures distributed tracing with Cloud Trace export and
structured JSON logging with structlog.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

import structlog


def setup_tracing(service_name: str = "creative-director", exporter: str = "console"):
    """Set up OpenTelemetry tracing.

    Args:
        service_name: Name of the service for trace attribution.
        exporter: Export target — 'cloud_trace', 'console', or 'none'.
    """
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import (
            BatchSpanProcessor,
            ConsoleSpanExporter,
        )

        resource = Resource.create({
            "service.name": service_name,
            "service.version": os.getenv("APP_VERSION", "dev"),
        })

        provider = TracerProvider(resource=resource)

        if exporter == "cloud_trace":
            try:
                from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
                gcp_project = os.getenv("GCP_PROJECT_ID", "")
                cloud_exporter = CloudTraceSpanExporter(project_id=gcp_project)
                provider.add_span_processor(BatchSpanProcessor(cloud_exporter))
                logging.info("Tracing: exporting to Cloud Trace (project=%s)", gcp_project)
            except ImportError:
                logging.warning("Cloud Trace exporter not installed, falling back to console")
                provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        elif exporter == "console":
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
            logging.info("Tracing: exporting to console")
        else:
            logging.info("Tracing: disabled (exporter=%s)", exporter)

        trace.set_tracer_provider(provider)
        return trace.get_tracer(service_name)

    except ImportError:
        logging.warning("OpenTelemetry not installed — tracing disabled")
        return None


def setup_logging(log_level: str = "INFO", json_format: bool = True):
    """Set up structured logging with structlog.

    Args:
        log_level: Python log level string.
        json_format: If True, output JSON logs (for Cloud Logging). If False, human-readable.
    """
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer() if json_format else structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Set root logger level
    logging.basicConfig(
        format="%(message)s",
        level=getattr(logging, log_level.upper(), logging.INFO),
    )


def get_tracer(name: str = "creative-director"):
    """Get a tracer instance for creating spans."""
    try:
        from opentelemetry import trace
        return trace.get_tracer(name)
    except ImportError:
        return None


def get_logger(name: str = "creative-director") -> structlog.stdlib.BoundLogger:
    """Get a structlog logger instance."""
    return structlog.get_logger(name)
