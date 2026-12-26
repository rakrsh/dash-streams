"""In-process OpenTelemetry SDK emitter for integration scenarios."""

from __future__ import annotations

from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter


class OTelScenarioEmitter:
    def __init__(self) -> None:
        self.metric_reader = InMemoryMetricReader()
        self.meter_provider = MeterProvider(metric_readers=[self.metric_reader])
        self.meter = self.meter_provider.get_meter("dash-streams.integration")
        self.request_counter = self.meter.create_counter(
            "app.requests",
            unit="{request}",
            description="Integration scenario request count",
        )
        self.request_duration = self.meter.create_histogram(
            "app.request.duration",
            unit="ms",
            description="Integration scenario request duration",
        )

        self.span_exporter = InMemorySpanExporter()
        self.tracer_provider = TracerProvider()
        self.tracer_provider.add_span_processor(SimpleSpanProcessor(self.span_exporter))
        self.tracer = self.tracer_provider.get_tracer("dash-streams.integration")

    def record_request(self, duration_ms: float, status: str) -> None:
        attributes = {"http.status_code": status}
        self.request_counter.add(1, attributes)
        self.request_duration.record(duration_ms, attributes)

    def create_span(self, name: str, duration_ms: float, status: str) -> dict[str, object]:
        with self.tracer.start_as_current_span(name) as span:
            span.set_attribute("http.status_code", status)
            span.set_attribute("scenario.duration_ms", duration_ms)
            if status.startswith("5") or status == "ERROR":
                span.set_status("ERROR")
        finished = self.span_exporter.get_finished_spans()[-1]
        return {
            "traceId": format(finished.context.trace_id, "032x"),
            "spanId": format(finished.context.span_id, "016x"),
            "name": finished.name,
            "status": status,
            "durationMs": duration_ms,
            "kind": "trace",
            "attributes": dict(finished.attributes or {}),
        }
