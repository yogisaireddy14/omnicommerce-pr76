"""OmniCommerce sidecar: one per service, in front of the real service process (like a service-mesh proxy).

What it does for its service:
  * every request in or out becomes an OpenTelemetry span (W3C trace context is propagated), exported
    over OTLP/HTTP to the local OpenTelemetry Collector; errors are also sent as OTLP logs
  * POST /api/v1/<service>           the service's command: before it runs, the sidecar reads each HTTP
                                     dependency from service.json (GET /api/v1/<dep>/<id>), in parallel;
                                     after it succeeds it publishes the events this service produces
                                     (contracts/events/catalog.json) to every consumer
  * POST /events/<Event>             event delivery: checked against the schema this service was deployed
                                     with, then handed to the service's own /events/<kebab-name> handler
  * api-gateway only                 /api/v1/<other>/... is routed to that service

Contracts are learned at deploy time and kept until the next deploy of *this* service:
  * events: the schema in the checkout when the sidecar (re)loaded
  * HTTP: the fields of the first successful response from each dependency route
So a provider that changes shape breaks the consumers that were not redeployed with it, exactly as in
production, and the failures show up in the traces.

Run by ops/omni.py; not meant to be started by hand.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import random
import re
import sys
import time
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, web
from opentelemetry import propagate
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.metrics import Observation
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import SpanKind, Status, StatusCode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "omnictl"))
import topology as topo  # noqa: E402

HOP = {"host", "content-length", "transfer-encoding", "connection", "keep-alive", "accept-encoding"}
ID_SEGMENT = re.compile(r"^[^/]+$")


class Sidecar:
    def __init__(self, root: Path, service: str, port: int, upstream: int, version: str):
        self.root, self.service, self.port = root, service, port
        self.upstream, self.version = upstream, version
        self.admin_token = os.environ.get("OMNI_ADMIN_TOKEN", "")
        self.http: ClientSession | None = None
        self._setup_otel()
        self.load()

    # ---------- configuration (re-read on every deploy of this service) ----------
    def load(self):
        self.all = topo.services(self.root)
        me = self.all[self.service]
        self.short = me["short"]
        self.deps = [d for d in me.get("dependencies") or [] if d in self.all]
        self.by_short = {m["short"]: n for n, m in self.all.items()}
        self.produces = {e: topo.schema(self.root, e) for e in topo.produced_by(self.root, self.service)}
        self.consumes = {e: topo.schema(self.root, e) for e in topo.consumed_by(self.root, self.service)}
        self.consumers = {e: [c for c in (topo.catalog(self.root)[e].get("consumers") or []) if c in self.all] for e in self.produces}
        self.http_contracts: dict[str, set[str]] = {}   # "dep GET /api/v1/x/{id}" -> fields first seen
        self.loaded_at = time.time()

    def _setup_otel(self):
        environment = os.environ.get("DEPLOYMENT_ENVIRONMENT") or os.environ.get("OMNI_ENV", "production")
        attrs = {"service.name": self.service, "service.namespace": os.environ.get("TELEMETRY_NAMESPACE", "omnicommerce"),
                 "service.version": self.version, "deployment.environment": environment,
                 "deployment.environment.name": environment}
        if os.environ.get("CHANGERADAR_APP_ID"):
            attrs["changeradar.application_id"] = os.environ["CHANGERADAR_APP_ID"]
        self.resource = Resource.create(attrs)
        endpoint = (os.environ.get("OMNI_TELEMETRY_ENDPOINT") or os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT") or "http://127.0.0.1:4318").rstrip("/")
        provider = TracerProvider(resource=self.resource)
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint}/v1/traces"), schedule_delay_millis=2000, max_export_batch_size=400))
        self.provider = provider
        self.tracer = provider.get_tracer("omnicommerce.sidecar", self.version)
        logs = LoggerProvider(resource=self.resource)
        logs.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(endpoint=f"{endpoint}/v1/logs"), schedule_delay_millis=2000, max_export_batch_size=400))
        self.logs = logs
        self.log = logging.getLogger(self.service)
        self.log.setLevel(logging.INFO)
        self.log.propagate = False
        for h in list(self.log.handlers):
            self.log.removeHandler(h)
        self.log.addHandler(LoggingHandler(level=logging.WARNING, logger_provider=logs))
        self.log.addHandler(logging.StreamHandler(sys.stdout))
        reader = PeriodicExportingMetricReader(OTLPMetricExporter(endpoint=f"{endpoint}/v1/metrics"),
                    export_interval_millis=max(5, int(os.environ.get("OMNI_METRIC_EXPORT_SECONDS", "30"))) * 1000)
        self.metrics = MeterProvider(resource=self.resource, metric_readers=[reader])
        meter = self.metrics.get_meter("omnicommerce.sidecar", self.version)
        self.request_count = meter.create_counter("http.server.requests", unit="{request}", description="Requests handled by the service sidecar")
        self.request_duration = meter.create_histogram("http.server.request.duration", unit="s", description="Time spent handling a request in the sidecar")
        meter.create_observable_counter("omni.sidecar.cpu.time", callbacks=[lambda options: [Observation(time.process_time())]],
                                        unit="s", description="Measured CPU time of this sidecar process, not the application process")

    # ---------- helpers ----------
    @staticmethod
    def route(path: str) -> str:
        parts = path.strip("/").split("/")
        if len(parts) >= 4 and parts[0] == "api" and parts[1] == "v1":
            return "/" + "/".join(parts[:3] + ["{id}"] + parts[4:])
        return path or "/"

    async def call(self, method: str, target: str, path: str, body=None, headers=None):
        """Client call to another service's sidecar, as a CLIENT span with peer.service."""
        meta = self.all[target]
        url = f"http://127.0.0.1:{meta['port']}{path}"
        name = f"{method} {self.route(path)}"
        with self.tracer.start_as_current_span(name, kind=SpanKind.CLIENT) as span:
            span.set_attribute("peer.service", target)
            span.set_attribute("http.request.method", method)
            span.set_attribute("url.full", url)
            span.set_attribute("server.address", "127.0.0.1")
            span.set_attribute("server.port", meta["port"])
            h = dict(headers or {})
            propagate.inject(h)
            try:
                async with self.http.request(method, url, json=body, headers=h) as r:
                    raw = await r.read()
                    status = r.status
            except Exception as exc:  # connection refused, timeout
                span.set_attribute("http.response.status_code", 503)
                span.set_attribute("error.type", type(exc).__name__)
                span.set_status(Status(StatusCode.ERROR, f"{target} unreachable"))
                return 503, {"error": f"{target} unreachable ({type(exc).__name__})"}, b""
            span.set_attribute("http.response.status_code", status)
            if status >= 500:
                span.set_status(Status(StatusCode.ERROR))
            try:
                data = json.loads(raw) if raw else None
            except ValueError:
                data = None
            return status, data, raw

    async def upstream_call(self, request: web.Request, raw: bytes, path: str | None = None):
        url = f"http://127.0.0.1:{self.upstream}{path or request.path_qs}"
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
        propagate.inject(headers)
        try:
            async with self.http.request(request.method, url, data=raw or None, headers=headers) as r:
                return r.status, await r.read(), r.headers.get("Content-Type", "application/json")
        except Exception as exc:
            return 503, json.dumps({"error": f"{self.service} is not running ({type(exc).__name__})"}).encode(), "application/json"

    # ---------- behaviour ----------
    async def read_dependencies(self, entity_id: str) -> list[str]:
        async def one(dep):
            path = f"/api/v1/{self.all[dep]['short']}/{entity_id}"
            status, data, _ = await self.call("GET", dep, path)
            key = f"{dep} GET {self.route(path)}"
            if status >= 500 or status == 503:
                return f"{dep} failed ({status})"
            if status >= 400:
                return f"{dep} rejected the read ({status})"
            if isinstance(data, dict):
                fields = set(data)
                learned = self.http_contracts.setdefault(key, fields)
                missing = sorted(learned - fields)
                if missing:
                    return f"{dep} response no longer has {', '.join(missing)} (read by {self.service})"
            return None
        results = await asyncio.gather(*(one(d) for d in self.deps))
        return [r for r in results if r]

    @staticmethod
    def sample(field: str, kind: str, n: str):
        return {"integer": 1, "number": 1.0, "boolean": True, "object": {}, "array": []}.get(kind, f"{field}-{n}")

    async def publish(self, event: str, data: dict | None, entity_id: str):
        body = {f: self.sample(f, k, entity_id) for f, k in self.produces[event].items()}
        for k, v in (data or {}).items():
            if k in body:
                body[k] = v
        await asyncio.gather(*(self.call("POST", c, f"/events/{event}", body, {"X-Omni-Event": event})
                               for c in self.consumers.get(event, [])))

    def check_event(self, event: str, body) -> list[str]:
        expected = self.consumes.get(event) or {}
        if not isinstance(body, dict):
            return ["body is not a JSON object"]
        problems = [f"missing {f}" for f in expected if f not in body]
        kinds = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list}
        for f, k in expected.items():
            if f in body and body[f] is not None and k in kinds and not isinstance(body[f], kinds[k]):
                problems.append(f"{f} is {type(body[f]).__name__}, expected {k}")
        return problems

    async def handle(self, request: web.Request) -> web.StreamResponse:
        if request.path.startswith("/_omni/"):
            return await self.admin(request)
        raw = await request.read()
        ctx = propagate.extract(request.headers)
        route = self.route(request.path)
        started = time.perf_counter()
        with self.tracer.start_as_current_span(f"{request.method} {route}", context=ctx, kind=SpanKind.SERVER) as span:
            span.set_attribute("http.request.method", request.method)
            span.set_attribute("http.route", route)
            span.set_attribute("url.path", request.path)
            status, payload, ctype = await self.dispatch(request, raw, span)
            span.set_attribute("http.response.status_code", status)
            if status >= 500:
                span.set_status(Status(StatusCode.ERROR))
        metric_attrs = {"http.request.method": request.method, "http.route": route, "http.response.status_code": status}
        self.request_count.add(1, metric_attrs)
        self.request_duration.record(time.perf_counter() - started, metric_attrs)
        return web.Response(status=status, body=payload, content_type=(ctype or "application/json").split(";")[0])

    async def dispatch(self, request: web.Request, raw: bytes, span):
        parts = request.path.strip("/").split("/")
        body = None
        if raw:
            try:
                body = json.loads(raw)
            except ValueError:
                body = None

        # api-gateway: route /api/v1/<other>/... to that service
        if self.service == "api-gateway" and len(parts) >= 3 and parts[:2] == ["api", "v1"] and parts[2] != self.short:
            target = self.by_short.get(parts[2])
            if not target:
                return 404, json.dumps({"error": f"no service for /{parts[2]}"}).encode(), "application/json"
            headers = {k: v for k, v in request.headers.items() if k.lower() in ("x-roles", "authorization", "x-user")}
            status, data, rawr = await self.call(request.method, target, request.path_qs, body, headers)
            return status, (rawr or json.dumps(data or {}).encode()), "application/json"

        # event delivery
        if request.method == "POST" and len(parts) == 2 and parts[0] == "events" and parts[1] in self.consumes:
            event = parts[1]
            span.set_attribute("messaging.destination.name", event)
            problems = self.check_event(event, body)
            if problems:
                msg = f"{self.service} cannot process {event}: {'; '.join(problems)} (deployed with the old schema)"
                self.log.error(msg)
                return 500, json.dumps({"error": msg}).encode(), "application/json"
            status, rawr, ctype = await self.upstream_call(request, raw, f"/events/{topo.kebab(event)}")
            if status == 404:  # the service has no handler of its own: accepted
                return 202, json.dumps({"accepted": True}).encode(), "application/json"
            return status, rawr, ctype

        is_command = request.method == "POST" and len(parts) >= 3 and parts[:3] == ["api", "v1", self.short]
        entity = str((body or {}).get("entity_id") or (body or {}).get("id") or (parts[3] if len(parts) > 3 else random.randint(1000, 9999)))
        if is_command and len(parts) == 3 and self.deps:
            problems = await self.read_dependencies(entity)
            if problems:
                msg = f"{self.service} {request.method} {request.path} failed: {'; '.join(problems)}"
                self.log.error(msg)
                return 502, json.dumps({"error": msg}).encode(), "application/json"

        status, rawr, ctype = await self.upstream_call(request, raw)
        if status >= 500:
            self.log.error(f"{self.service} {request.method} {request.path} returned {status}")
        if is_command and status < 400 and self.produces:
            try:
                data = json.loads(rawr) if rawr else {}
            except ValueError:
                data = {}
            named = data.get("event") if isinstance(data, dict) else None
            events = [named] if named in self.produces else (list(self.produces) if len(parts) == 3 else [])
            for e in events:
                asyncio.ensure_future(self.publish(e, data if isinstance(data, dict) else None, entity))
        return status, rawr, ctype

    async def admin(self, request: web.Request):
        if request.remote not in ("127.0.0.1", "::1") or request.headers.get("X-Omni-Admin") != self.admin_token:
            return web.json_response({"error": "forbidden"}, status=403)
        if request.path == "/_omni/state":
            return web.json_response({"service": self.service, "upstream": self.upstream, "version": self.version,
                                      "loaded_at": self.loaded_at, "consumes": self.consumes, "produces": list(self.produces),
                                      "http_contracts": {k: sorted(v) for k, v in self.http_contracts.items()}})
        if request.path == "/_omni/reload" and request.method == "POST":
            data = await request.json()
            self.upstream = int(data["upstream"])
            if data.get("version") and data["version"] != self.version:
                self.version = data["version"]
                old = (self.provider, self.logs, self.metrics)
                self._setup_otel()
                for p in old:
                    p.shutdown()  # new service.version on the spans from now on
            self.load()
            self.log.info(f"{self.service} now serving {self.version} from port {self.upstream}")
            return web.json_response({"ok": True, "upstream": self.upstream, "version": self.version})
        return web.json_response({"error": "unknown admin path"}, status=404)

    async def start(self):
        self.http = ClientSession(timeout=ClientTimeout(total=5))
        app = web.Application(client_max_size=4 * 1024 * 1024)
        app.router.add_route("*", "/{tail:.*}", self.handle)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", self.port).start()
        self.log.info(f"sidecar for {self.service} on :{self.port} -> :{self.upstream} ({self.version})")
        while True:
            await asyncio.sleep(3600)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--service", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--upstream", type=int, required=True)
    ap.add_argument("--version", default="dev")
    ap.add_argument("--root", default=None)
    a = ap.parse_args()
    root = topo.repo_root(a.root)
    asyncio.run(Sidecar(root, a.service, a.port, a.upstream, a.version).start())


if __name__ == "__main__":
    main()
