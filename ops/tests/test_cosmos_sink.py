import importlib.util
from pathlib import Path
import sys
import types

import pytest

spec = importlib.util.spec_from_file_location("cosmos_sink", Path(__file__).parents[1] / "collector" / "cosmos_sink.py")
sink = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sink)


def test_split_preserves_resource_attributes_and_all_spans(monkeypatch):
    monkeypatch.setattr(sink, "MAX_BODY_BYTES", 260)
    attrs = [{"key": "service.name", "value": {"stringValue": "orders"}}]
    spans = [{"name": str(i), "traceId": "x" * 20} for i in range(8)]
    body = {"resourceSpans": [{"resource": {"attributes": attrs},
                              "scopeSpans": [{"spans": spans}]}]}
    items = list(sink.make_items("traces", "app", body))
    assert len(items) > 1
    assert all(item["partitionKey"] == "app" for item in items)
    resources = [item["payload"]["resourceSpans"][0] for item in items]
    assert all(resource["resource"]["attributes"] == attrs for resource in resources)
    assert [span for resource in resources for span in resource["scopeSpans"][0]["spans"]] == spans
    assert [item["id"] for item in items] == [item["id"] for item in sink.make_items("traces", "app", body)]


def test_unsplittable_record_is_rejected(monkeypatch):
    monkeypatch.setattr(sink, "MAX_BODY_BYTES", 60)
    with pytest.raises(ValueError):
        list(sink.make_items("logs", "app", {"resourceLogs": [{"scopeLogs": [{"logRecords": [{"body": "x" * 200}]}]}]}))


def test_partial_write_can_be_retried(monkeypatch):
    monkeypatch.setattr(sink, "MAX_BODY_BYTES", 80)
    class Conflict(Exception):
        pass
    modules = {name: types.ModuleType(name) for name in ("azure", "azure.core", "azure.core.exceptions")}
    modules["azure.core.exceptions"].ResourceExistsError = Conflict
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    class Container:
        def __init__(self):
            self.items = {}
            self.fail = True
        def create_item(self, body):
            if body["id"] in self.items:
                raise Conflict()
            if self.items and self.fail:
                self.fail = False
                raise RuntimeError("network")
            self.items[body["id"]] = body
    container = Container()
    body = {"resourceSpans": [{"scopeSpans": [{"spans": [{"name": str(i)} for i in range(10)]}]}]}
    with pytest.raises(RuntimeError):
        sink.store(container, "traces", "app", body)
    sink.store(container, "traces", "app", body)
    assert len(container.items) == len(list(sink.make_items("traces", "app", body)))
