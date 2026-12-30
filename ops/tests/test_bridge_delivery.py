"""The fallback bridge must not acknowledge rejected telemetry."""
import asyncio
import importlib.util
from pathlib import Path


def _bridge():
    path = Path(__file__).resolve().parents[1] / "collector" / "bridge.py"
    spec = importlib.util.spec_from_file_location("bridge_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_delivery_responses():
    bridge = _bridge()

    class Request:
        match_info = {"kind": "traces"}

        async def read(self):
            return b""

    class Reply:
        def __init__(self, status):
            self.status = status

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def text(self):
            return "test"

    class Session:
        def __init__(self, status):
            self.status = status

        def post(self, *args, **kwargs):
            if self.status is None:
                raise OSError("offline")
            return Reply(self.status)

    async def check():
        for upstream, expected in [(200, 200), (401, 400), (429, 503), (500, 503), (None, 503)]:
            bridge.http = Session(upstream)
            response = await bridge.receive(Request())
            assert response.status == expected

    asyncio.run(check())
