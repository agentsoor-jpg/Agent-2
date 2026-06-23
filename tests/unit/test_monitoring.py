"""Unit tests for monitoring modules."""
import time
import pytest
from monitoring.metrics import MetricsCollector
from monitoring.tracer import Tracer, Span


class TestMetrics:
    def test_counter(self):
        m = MetricsCollector(use_redis=False)
        m.increment("test_counter")
        m.increment("test_counter", 2)
        assert m.get_counters()["test_counter"] == 3

    def test_gauge(self):
        m = MetricsCollector(use_redis=False)
        m.gauge("test_gauge", 42)
        assert m.get_gauges()["test_gauge"] == 42

    def test_histogram(self):
        m = MetricsCollector(use_redis=False)
        for v in [1, 2, 3, 4, 5]:
            m.histogram("latency", v)
        h = m.get_histograms()["latency"]
        assert h["count"] == 5
        assert h["min"] == 1
        assert h["max"] == 5
        assert h["avg"] == 3

    def test_record_task(self):
        m = MetricsCollector(use_redis=False)
        m.record_task("openhands", True, 1.5)
        m.record_task("openhands", False, 2.0)
        counters = m.get_counters()
        assert counters["tasks.total{agent=openhands}"] == 2
        assert counters["tasks.success{agent=openhands}"] == 1
        assert counters["tasks.failed{agent=openhands}"] == 1

    def test_reset(self):
        m = MetricsCollector(use_redis=False)
        m.increment("x")
        m.reset()
        assert len(m.get_counters()) == 0


class TestTracer:
    def test_span_creation(self):
        t = Tracer(use_redis=False)
        span = t.start_span("test_operation")
        assert span.name == "test_operation"
        assert span.trace_id
        assert span.span_id

    def test_span_finish(self):
        t = Tracer(use_redis=False)
        span = t.start_span("test_op")
        time.sleep(0.01)
        t.finish_span(span)
        assert span.end_time is not None
        assert span.duration_s > 0
        assert span.status == "ok"

    def test_span_error(self):
        t = Tracer(use_redis=False)
        span = t.start_span("failing_op")
        t.finish_span(span, status="error", error="Something went wrong")
        assert span.status == "error"
        assert span.error == "Something went wrong"

    def test_span_tags_and_events(self):
        t = Tracer(use_redis=False)
        span = t.start_span("tagged_op")
        span.tag("user", "test_user")
        span.event("checkpoint", detail="step1")
        t.finish_span(span)
        assert span.tags["user"] == "test_user"
        assert len(span.events) == 1
        assert span.events[0]["name"] == "checkpoint"

    def test_get_trace(self):
        t = Tracer(use_redis=False)
        s1 = t.start_span("op1")
        s2 = t.start_span("op2", trace_id=s1.trace_id, parent_id=s1.span_id)
        t.finish_span(s1)
        t.finish_span(s2)
        trace = t.get_trace(s1.trace_id)
        assert len(trace) == 2
