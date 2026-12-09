"""Stand-in for a service whose toolchain (Java/Go/.NET) is not installed on this machine.

Answers the scaffold's contract (GET /health, GET /api/v1/<short>/{id}, POST /api/v1/<short>,
POST /events/<name>) so the rest of the system runs. It does NOT run the service's own code, so changes to
that service's source have no effect while it runs as a stand-in. `omni.py status` shows mode "stand-in".
"""
import argparse
import sys
from pathlib import Path

from aiohttp import web

sys.path.insert(0, str(Path(__file__).resolve().parent / "omnictl"))
import topology as topo  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--service", required=True)
ap.add_argument("--port", type=int, required=True)
a = ap.parse_args()
short = topo.short(a.service)


async def health(_):
    return web.json_response({"service": a.service, "status": "UP", "stand_in": True})


async def get(req):
    return web.json_response({"service": a.service, "id": req.match_info["id"], "status": "FOUND"})


async def post(req):
    body = await req.json() if req.can_read_body else {}
    return web.json_response({"service": a.service, "accepted": True, "payload": body}, status=202)


async def event(_):
    return web.json_response({"accepted": True}, status=202)

app = web.Application()
app.router.add_get("/health", health)
app.router.add_get(f"/api/v1/{short}/{{id}}", get)
app.router.add_post(f"/api/v1/{short}", post)
app.router.add_post(f"/api/v1/{short}/{{id}}/{{action}}", post)
app.router.add_post("/events/{name}", event)
web.run_app(app, host="127.0.0.1", port=a.port, print=None)
