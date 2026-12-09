"""Steady customer traffic through the api-gateway (default 2 requests/second).

Mix: 55% reads GET /api/v1/<svc>/<id>, 40% commands POST /api/v1/<svc>, 5% order payments
POST /api/v1/order/<id>/paid. Prints a one-line summary every 30 seconds.
    python ops/omni.py traffic --rps 3
"""
import argparse
import asyncio
import random
import sys
import time
from collections import Counter
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout

sys.path.insert(0, str(Path(__file__).resolve().parent / "omnictl"))
import topology as topo  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--rps", type=float, default=2.0)
ap.add_argument("--minutes", type=float, default=0, help="0 = run until stopped")
a = ap.parse_args()
svcs = topo.services(topo.repo_root(__file__))
gw = svcs["api-gateway"]["port"]
weights = {"order": 6, "cart": 5, "product": 5, "search": 5, "shipping": 4, "pricing": 3, "user": 3, "payment": 3, "inventory": 2, "review": 2}
targets = [m["short"] for n, m in svcs.items() if n != "api-gateway"]
w = [weights.get(t, 1) for t in targets]
stats = Counter()


async def one(s):
    t = random.choices(targets, w)[0]
    eid = str(random.randint(1000, 1999))
    r = random.random()
    try:
        if r < 0.05:
            url, method, body = f"/api/v1/order/{eid}/paid", "POST", None
        elif r < 0.45:
            url, method, body = f"/api/v1/{t}", "POST", {"entity_id": eid, "id": eid, "payload": {"source": "traffic"}}
        else:
            url, method, body = f"/api/v1/{t}/{eid}", "GET", None
        async with s.request(method, f"http://127.0.0.1:{gw}{url}", json=body) as resp:
            await resp.read()
            stats[f"{resp.status // 100}xx"] += 1
    except Exception:
        stats["unreachable"] += 1


async def main():
    end = time.time() + a.minutes * 60 if a.minutes else None
    last = time.time()
    async with ClientSession(timeout=ClientTimeout(total=10)) as s:
        while not end or time.time() < end:
            asyncio.ensure_future(one(s))
            await asyncio.sleep(random.expovariate(a.rps))
            if time.time() - last >= 30:
                print(time.strftime("%H:%M:%S"), dict(stats), flush=True)
                stats.clear(); last = time.time()

asyncio.run(main())
