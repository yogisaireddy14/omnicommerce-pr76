"""Portable producer telemetry regression checks; no live cloud credentials or traffic."""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

ROOT = Path(__file__).resolve().parents[2]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def sidecar(monkeypatch):
    module = load(ROOT / "ops/sidecar/sidecar.py", "producer_sidecar_test")
    reader = InMemoryMetricReader()
    monkeypatch.setenv("TELEMETRY_NAMESPACE", "example-shop")
    monkeypatch.setenv("DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("OTEL_SERVICE_NAME", "app1")
    monkeypatch.setenv("OMNI_TELEMETRY_ENDPOINT", "http://127.0.0.1:4318")
    monkeypatch.setattr(module, "PeriodicExportingMetricReader", lambda *a, **k: reader)
    monkeypatch.setattr(module, "OTLPMetricExporter", lambda *a, **k: None)
    for name in ("OTLPSpanExporter", "OTLPLogExporter", "BatchSpanProcessor", "BatchLogRecordProcessor"):
        monkeypatch.setattr(module, name, lambda *a, **k: MagicMock())
    instance = module.Sidecar(ROOT, "fraud-detection-service", 0, 0, "test")
    yield module, instance, reader
    instance.provider.shutdown()
    instance.logs.shutdown()
    instance.metrics.shutdown()


def test_resource_identity(sidecar):
    _, instance, _ = sidecar
    assert instance.resource.attributes["service.name"] == "fraud-detection-service"
    assert instance.resource.attributes["service.namespace"] == "example-shop"
    assert instance.resource.attributes["deployment.environment.name"] == "production"


def test_actual_request_measurements(sidecar):
    _, instance, reader = sidecar
    async def dispatch(request, raw, span):
        await asyncio.sleep(0.001)
        return 503, b'{"error":"test upstream unavailable"}', "application/json"
    async def read():
        return b""
    instance.dispatch = dispatch
    request = SimpleNamespace(path="/api/v1/fraud-detection/123", method="GET", headers={}, read=read)
    assert asyncio.run(instance.handle(request)).status == 503
    metrics = {m.name: m for rm in reader.get_metrics_data().resource_metrics for sm in rm.scope_metrics for m in sm.metrics}
    assert metrics["http.server.requests"].data.data_points[0].value == 1
    point = metrics["http.server.request.duration"].data.data_points[0]
    assert point.sum > 0 and point.attributes["http.response.status_code"] == 503
    assert metrics["omni.sidecar.cpu.time"].data.data_points[0].value > 0


def test_all_twenty_service_names_remain_distinct(sidecar, monkeypatch):
    module, _, _ = sidecar
    monkeypatch.setattr(module, "MeterProvider", lambda *a, **k: MagicMock())
    names = []
    for name in module.topo.services(ROOT):
        instance = module.Sidecar(ROOT, name, 0, 0, "test")
        names.append(instance.resource.attributes["service.name"])
        instance.provider.shutdown()
        instance.logs.shutdown()
        instance.metrics.shutdown()
    assert len(names) == len(set(names)) == 20
    assert "app1" not in names


def test_grafana_mode_refuses_direct_bridge_fallback(monkeypatch, tmp_path):
    module = load(ROOT / "ops/omni.py", "collector_selection_test")
    monkeypatch.setenv("OMNI_TELEMETRY_BACKEND", "grafana_cloud")
    monkeypatch.delenv("OTELCOL_CONTRIB_PATH", raising=False)
    monkeypatch.setattr(module, "HERE", tmp_path)
    monkeypatch.setattr(module, "tool", lambda name: None)
    monkeypatch.setattr(module, "alive", lambda pid: False)
    with pytest.raises(RuntimeError, match="requires otelcol-contrib"):
        module.start_collector({})


def test_running_legacy_collector_cannot_be_silently_reused(monkeypatch):
    module = load(ROOT / "ops/omni.py", "collector_migration_test")
    monkeypatch.setenv("OMNI_TELEMETRY_BACKEND", "grafana_cloud")
    monkeypatch.setattr(module, "alive", lambda pid: True)
    with pytest.raises(RuntimeError, match="another telemetry backend"):
        module.start_collector({"collector_pid": 123})
