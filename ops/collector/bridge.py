"""Fallback when the OpenTelemetry Collector is not installed: a minimal OTLP/HTTP bridge.

Receives OTLP/HTTP protobuf on 127.0.0.1:4318 (/v1/traces, /v1/logs, /v1/metrics), converts each request to
OTLP JSON (hex trace/span ids, integer enums - the same JSON the Collector's `encoding: json` sends) and
forwards it to ChangeRadar with the ingestion token. It does not batch or retry like the real Collector;
use otelcol-contrib for anything beyond a local test.
"""
import asyncio
import base64
import os
import sys
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, web
from google.protobuf.json_format import MessageToDict
from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import ExportMetricsServiceRequest
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

env = Path(__file__).resolve().parents[1] / "omni.env"
if env.exists():
    for line in env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())
CR = os.environ.get("CHANGERADAR_URL", "http://127.0.0.1:8000").rstrip("/")
APP = os.environ.get("CHANGERADAR_APP_ID", "")
TOKEN = os.environ.get("CHANGERADAR_INGEST_TOKEN", "")
KINDS = {"traces": ExportTraceServiceRequest, "logs": ExportLogsServiceRequest, "metrics": ExportMetricsServiceRequest}
IDS = ("traceId", "spanId", "parentSpanId")
http: ClientSession | None = None


def hex_ids(node):
    if isinstance(node, dict):
        for k, v in list(node.items()):
            if k in IDS and isinstance(v, str) and v:
                node[k] = base64.b64decode(v).hex()
            else:
                hex_ids(v)
    elif isinstance(node, list):
        for v in node:
            hex_ids(v)
    return node


async def receive(request):
    kind = request.match_info["kind"]
    msg = KINDS[kind]()
    msg.ParseFromString(await request.read())
    body = hex_ids(MessageToDict(msg, use_integers_for_enums=True))
    try:
        async with http.post(f"{CR}/api/v1/operations/otlp/v1/{kind}", params={"application_id": APP} if APP else None,
                             json=body, headers={"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}) as r:
            if r.status >= 300:
                print(f"ChangeRadar refused {kind}: {r.status} {(await r.text())[:300]}", flush=True)
                # Never acknowledge data that ChangeRadar rejected.  Retryable
                # failures must be visible to the upstream OTLP exporter.
                status = 503 if r.status == 429 or r.status >= 500 else 400
                return web.Response(status=status, body=b"", content_type="application/x-protobuf")
    except Exception as exc:
        print(f"ChangeRadar unreachable for {kind}: {type(exc).__name__}", flush=True)
        return web.Response(status=503, body=b"", content_type="application/x-protobuf")
    return web.Response(status=200, body=b"", content_type="application/x-protobuf")


async def main():
    global http
    http = ClientSession(timeout=ClientTimeout(total=20))
    app = web.Application(client_max_size=16 * 1024 * 1024)
    app.router.add_post("/v1/{kind:traces|logs|metrics}", receive)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 4318).start()
    print(f"OTLP bridge on 127.0.0.1:4318 -> {CR} (app {APP or 'from resource attribute'})", flush=True)
    if not TOKEN:
        print("WARNING CHANGERADAR_INGEST_TOKEN is not set: ChangeRadar will reject the data", flush=True)
    await asyncio.Event().wait()

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
