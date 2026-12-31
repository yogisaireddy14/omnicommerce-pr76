#!/usr/bin/env python3
"""OmniCommerce local runtime: run all 20 services with tracing sidecars, deploy commits, roll back.

    python ops/omni.py setup                 create ops/.venv, install sidecar + Python/Node service deps, check toolchains
    python ops/omni.py up                    build and start every service + its sidecar + the telemetry collector
    python ops/omni.py status                what runs where, which version
    python ops/omni.py deploy <git-ref>      blue/green deploy of the services a commit changes (git diff vs deployed)
    python ops/omni.py rollback              deploy the previously deployed commit again
    python ops/omni.py agent                 deploy agent for CI (POST /deploy) + ChangeRadar webhook relay, port 8099
    python ops/omni.py traffic [--rps 2]     steady customer traffic through the api-gateway
    python ops/omni.py logs <service>        tail a service's log
    python ops/omni.py down                  stop everything

Environment (or ops/omni.env, KEY=VALUE lines):
    CHANGERADAR_URL            http://127.0.0.1:8000
    CHANGERADAR_APP_ID         the OmniCommerce application id in ChangeRadar
    CHANGERADAR_INGEST_TOKEN   ChangeRadar ingestion token (crk_...), used by the collector
    OMNI_DEPLOY_TOKEN          shared secret CI sends to the deploy agent
    OMNI_ENV                   environment name on spans and deployments (default production)
    OMNI_STAND_IN              1 = run a stand-in for services whose toolchain is missing (clearly logged)
    OMNI_STAND_IN_LANGS        e.g. "dotnet" = always use stand-ins for that language (toolchain present but unusable)
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "omnictl"))
import topology as topo  # noqa: E402

ROOT = topo.repo_root(HERE)
STATE_DIR = HERE / ".state"
STATE = STATE_DIR / "state.json"
LOGS = STATE_DIR / "logs"
BUILDS = STATE_DIR / "builds"
WIN = os.name == "nt"
VENV = HERE / ".venv"
VPY = VENV / ("Scripts/python.exe" if WIN else "bin/python")           # sidecars, agent, collector bridge
SVENV = HERE / ".venv-services"                                        # the Python services' own dependencies
SPY = SVENV / ("Scripts/python.exe" if WIN else "bin/python")
HEALTH_TIMEOUT = {"java": 180, "dotnet": 90, "go": 60, "node": 30, "python": 30, "stand-in": 20}
COLLECTOR_PORT = 4318


# ---------------------------------------------------------------- basics
def load_env():
    f = HERE / "omni.env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    os.environ.setdefault("CHANGERADAR_URL", "http://127.0.0.1:8000")
    os.environ.setdefault("OMNI_ENV", "production")
    os.environ.setdefault("DEPLOYMENT_ENVIRONMENT", os.environ["OMNI_ENV"])
    os.environ.setdefault("TELEMETRY_NAMESPACE", "omnicommerce")
    os.environ.setdefault("OMNI_TELEMETRY_BACKEND", "changeradar")


def say(msg: str):
    print(f"[omni] {msg}", flush=True)


def read_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"services": {}, "admin_token": secrets.token_hex(16), "history": []}


def write_state(st: dict):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2), encoding="utf-8")
    tmp.replace(STATE)


def git(*args, check=True) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def tool(name: str) -> str | None:
    return shutil.which(name + (".cmd" if WIN and name in ("npm", "mvn") else "")) or shutil.which(name)


def alive(pid: int | None) -> bool:
    if not pid:
        return False
    if WIN:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def kill(pid: int | None):
    if not pid or not alive(pid):
        return
    if WIN:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        return
    try:
        os.killpg(pid, signal.SIGTERM)
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    for _ in range(30):
        if not alive(pid):
            return
        time.sleep(0.2)
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass


def spawn(cmd: list[str], cwd: Path, log: Path, env: dict | None = None) -> int:
    log.parent.mkdir(parents=True, exist_ok=True)
    out = open(log, "ab")
    out.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(map(str, cmd))}\n".encode())
    out.flush()
    kw = {"creationflags": 0x00000008 | 0x00000200} if WIN else {"start_new_session": True}  # DETACHED | NEW_GROUP
    p = subprocess.Popen([str(c) for c in cmd], cwd=cwd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         env={**os.environ, **(env or {})}, **kw)
    return p.pid


def http(method: str, url: str, body=None, headers=None, timeout=5):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw.decode(errors="replace")
    except Exception as e:
        return 0, str(e)


def wait_health(port: int, seconds: int) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        status, _ = http("GET", f"http://127.0.0.1:{port}/health", timeout=2)
        if status == 200:
            return True
        time.sleep(1)
    return False


# ---------------------------------------------------------------- build + run per language
def mode_for(meta: dict) -> str:
    need = {"java": ["java", "mvn"], "go": ["go"], "dotnet": ["dotnet"], "node": ["node", "npm"], "python": []}.get(meta["language"], [])
    forced = {x.strip() for x in os.environ.get("OMNI_STAND_IN_LANGS", "").split(",") if x.strip()}
    if meta["language"] in forced:
        return "stand-in"
    if all(tool(t) for t in need):
        return meta["language"]
    if os.environ.get("OMNI_STAND_IN") == "1":
        return "stand-in"
    raise RuntimeError(f"{meta['service']} needs {' + '.join(need)} on PATH (or set OMNI_STAND_IN=1 to run a stand-in)")


def build(name: str, meta: dict, version: str) -> dict:
    """Build into ops/.state/builds/<svc>/<version>; the running instance is never touched."""
    mode = mode_for(meta)
    d, out = meta["dir"], BUILDS / name / version
    out.mkdir(parents=True, exist_ok=True)
    log = LOGS / f"{name}.build.log"

    def run(cmd, cwd=None):
        LOGS.mkdir(parents=True, exist_ok=True)
        with open(log, "ab") as f:
            f.write(f"\n=== {time.strftime('%H:%M:%S')} {' '.join(map(str, cmd))}\n".encode())
            f.flush()
            r = subprocess.run([str(c) for c in cmd], cwd=cwd or d, stdout=f, stderr=subprocess.STDOUT)
        if r.returncode:
            raise RuntimeError(f"build of {name} failed: {' '.join(cmd)} (see {log})")

    if mode == "java":
        run([tool("mvn"), "-q", "-B", "-DskipTests", "package"])
        jars = [j for j in (d / "target").glob("*.jar") if not j.name.endswith(("-plain.jar", ".original"))]
        if not jars:
            raise RuntimeError(f"build of {name} produced no jar")
        shutil.copy2(jars[0], out / "app.jar")
        cmd = ["java", "-Xmx256m", "-jar", str(out / "app.jar"), "--server.port={port}", "--server.address=127.0.0.1"]
    elif mode == "go":
        src = out / "src"  # go mod tidy writes go.sum: build in a copy so the deploy checkout stays clean
        shutil.rmtree(src, ignore_errors=True)
        shutil.copytree(d, src)
        exe = out / ("app.exe" if WIN else "app")
        run([tool("go"), "mod", "tidy"], src)
        run([tool("go"), "build", "-o", str(exe), "."], src)
        cmd = [str(exe)]
    elif mode == "dotnet":
        run([tool("dotnet"), "build", "-c", "Release", "-o", str(out), "--nologo", "-v", "q"])
        dll = next(out.glob(f"{name}.dll"), None) or next(iter(sorted(out.glob("*.dll"))), None)
        cmd = [tool("dotnet"), str(dll), "--urls", "http://127.0.0.1:{port}"]
    elif mode == "node":
        run([tool("npm"), "install", "--no-audit", "--no-fund", "--loglevel=error"])
        cmd = [tool("node"), "server.js"]
    elif mode == "python":
        if (d / "requirements.txt").exists():
            run([str(SPY), "-m", "pip", "install", "-q", "-r", "requirements.txt"])
        cmd = [str(SPY), "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "{port}"]
    else:
        cmd = [str(VPY), str(HERE / "standin.py"), "--service", name, "--port", "{port}"]
    for old in sorted((BUILDS / name).iterdir(), key=lambda p: p.stat().st_mtime)[:-4]:
        shutil.rmtree(old, ignore_errors=True)  # keep the last few builds for rollback
    return {"mode": mode, "cmd": cmd}


def start_instance(name: str, meta: dict, built: dict, port: int, version: str) -> int:
    cmd = [c.replace("{port}", str(port)) for c in built["cmd"]]
    env = {"PORT": str(port), "SERVER_PORT": str(port), "ASPNETCORE_URLS": f"http://127.0.0.1:{port}",
           "OMNI_VERSION": version}
    return spawn(cmd, meta["dir"], LOGS / f"{name}.log", env)


def start_sidecar(name: str, meta: dict, upstream: int, version: str, st: dict) -> int:
    endpoint = os.environ.get("OMNI_TELEMETRY_ENDPOINT", f"http://127.0.0.1:{COLLECTOR_PORT}")
    env = {"OMNI_ADMIN_TOKEN": st["admin_token"], "OTEL_EXPORTER_OTLP_ENDPOINT": endpoint,
           "OMNI_TELEMETRY_ENDPOINT": endpoint}
    pid = spawn([VPY, HERE / "sidecar" / "sidecar.py", "--service", name, "--port", meta["port"], "--upstream", upstream,
                 "--version", version, "--root", ROOT], ROOT, LOGS / f"{name}.sidecar.log", env)
    return pid


def sidecar_reload(meta: dict, upstream: int, version: str, st: dict) -> bool:
    status, _ = http("POST", f"http://127.0.0.1:{meta['port']}/_omni/reload", {"upstream": upstream, "version": version},
                     {"X-Omni-Admin": st["admin_token"]})
    return status == 200


# ---------------------------------------------------------------- collector
def start_collector(st: dict):
    backend = os.environ.get("OMNI_TELEMETRY_BACKEND", "changeradar")
    if backend not in ("changeradar", "grafana_cloud", "cosmos"):
        raise RuntimeError("OMNI_TELEMETRY_BACKEND must be changeradar, grafana_cloud, or cosmos.")
    if alive(st.get("collector_pid")):
        if st.get("telemetry_backend", "changeradar") != backend:
            raise RuntimeError("The running collector uses another telemetry backend; stop it before switching.")
        return
    if backend == "grafana_cloud":
        found = os.environ.get("OTELCOL_CONTRIB_PATH") or tool("otelcol-contrib") or next(
            (str(p) for p in (HERE / "collector").glob("otelcol-contrib*") if p.suffix in ("", ".exe")), None)
        if not found:
            raise RuntimeError("Grafana Cloud requires otelcol-contrib. Install it or set OTELCOL_CONTRIB_PATH; the direct ChangeRadar bridge is not used.")
        for variable in ("GRAFANA_CLOUD_OTLP_ENDPOINT", "GRAFANA_OTLP_INSTANCE_ID", "GRAFANA_OTLP_TOKEN"):
            if not os.environ.get(variable):
                raise RuntimeError(f"Set {variable} in ops/omni.env for Grafana Cloud.")
        cfg = HERE / "collector" / "grafana-cloud.yaml"
        LOGS.mkdir(parents=True, exist_ok=True)
        with open(LOGS / "collector.log", "ab") as log:
            checked = subprocess.run([str(found), "validate", f"--config={cfg}"], cwd=HERE / "collector", stdout=log, stderr=subprocess.STDOUT)
        if checked.returncode:
            raise RuntimeError("Grafana collector configuration failed validation; see ops/.state/logs/collector.log.")
        st["collector_pid"] = spawn([found, f"--config={cfg}"], HERE / "collector", LOGS / "collector.log")
        st["collector"], st["telemetry_backend"] = str(found), backend
        say("Grafana Cloud collector started; sidecars export through the local receiver")
        return
    if backend == "cosmos":
        for variable in ("COSMOS_ENDPOINT", "COSMOS_DATABASE", "COSMOS_CONTAINER", "CHANGERADAR_APP_ID"):
            if not os.environ.get(variable):
                raise RuntimeError(f"Set {variable} in ops/omni.env for Cosmos telemetry.")
        st["collector_pid"] = spawn([VPY, HERE / "collector" / "bridge.py"], HERE / "collector", LOGS / "collector.log")
        st["collector"], st["telemetry_backend"] = "bridge.py (Cosmos)", backend
        say("Cosmos telemetry bridge starting; check collector.log for connection errors")
        return
    cfg = HERE / "collector" / "otelcol.yaml"
    for exe in ("otelcol-contrib", "otelcol"):
        found = tool(exe) or next((str(p) for p in (HERE / "collector").glob(exe + "*") if p.suffix in ("", ".exe")), None)
        if found:
            st["collector_pid"] = spawn([found, f"--config={cfg}"], HERE / "collector", LOGS / "collector.log")
            st["collector"] = found
            say(f"OpenTelemetry Collector started ({found})")
            return
    st["collector_pid"] = spawn([VPY, HERE / "collector" / "bridge.py"], HERE / "collector", LOGS / "collector.log")
    st["collector"] = "bridge.py (fallback: install otelcol-contrib for the real Collector)"
    say("No otelcol-contrib found: started the Python OTLP bridge instead (see ops/README.md)")


# ---------------------------------------------------------------- deploy
def current_version() -> str:
    return git("rev-parse", "--short=12", "HEAD")


def deploy_services(names: list[str], version: str, st: dict, why: dict | None = None) -> dict:
    """Blue/green: build all, start all new instances, then switch every sidecar, then stop the old ones.
    If anything fails before the switch, nothing changes."""
    svcs = topo.services(ROOT)
    started, plan = [], []
    try:
        for n in names:
            say(f"build {n} @ {version}" + (f"  ({'; '.join(why[n])})" if why and why.get(n) else ""))
            plan.append((n, build(n, svcs[n], version)))
        for n, built in plan:
            cur = st["services"].get(n, {})
            offset = topo.INTERNAL_OFFSETS[1] if cur.get("upstream") == svcs[n]["port"] + topo.INTERNAL_OFFSETS[0] else topo.INTERNAL_OFFSETS[0]
            port = svcs[n]["port"] + offset
            pid = start_instance(n, svcs[n], built, port, version)
            started.append((n, pid, port, built))
        for n, pid, port, built in started:
            if not wait_health(port, HEALTH_TIMEOUT.get(built["mode"], 60)):
                raise RuntimeError(f"{n} did not become healthy on :{port} (see ops/.state/logs/{n}.log)")
    except Exception:
        for _, pid, _, _ in started:
            kill(pid)
        raise
    olds = []
    for n, pid, port, built in started:
        cur = st["services"].get(n, {})
        if alive(cur.get("sidecar_pid")) and sidecar_reload(svcs[n], port, version, st):
            sc = cur["sidecar_pid"]
        else:
            kill(cur.get("sidecar_pid"))
            sc = start_sidecar(n, svcs[n], port, version, st)
        olds.append(cur.get("pid"))
        st["services"][n] = {"pid": pid, "upstream": port, "sidecar_pid": sc, "version": version, "mode": built["mode"],
                             "port": svcs[n]["port"], "deployed_at": time.time()}
        if built["mode"] == "stand-in":
            say(f"WARNING {n} runs as a STAND-IN (toolchain missing): its own code changes have no effect")
    time.sleep(2)  # let in-flight requests on the old instances finish
    for pid in olds:
        kill(pid)
    for n, _, _, _ in started:
        if not wait_health(svcs[n]["port"], 15):
            say(f"WARNING sidecar of {n} is not answering on :{svcs[n]['port']}")
    write_state(st)
    return {n: st["services"][n] for n, _, _, _ in started}


_deploy_lock = threading.Lock()


def deploy_ref(ref: str, fetch: bool = True) -> dict:
    """Deploy a commit: check it out, redeploy the services it changes compared with what is deployed."""
    with _deploy_lock:
        st = read_state()
        if fetch and git("remote", check=False):
            git("fetch", "--quiet", "origin", check=False)
        sha = git("rev-parse", f"{ref}^{{commit}}")
        prev = st.get("deployed_sha") or git("rev-parse", "HEAD")
        if sha == prev and st.get("services"):
            return {"sha": sha, "previous_sha": prev, "services": [], "message": "already deployed"}
        changed = [p for p in git("diff", "--name-only", prev, sha).splitlines() if p]
        git("checkout", "--quiet", "--detach", sha)
        why = topo.services_for_paths(ROOT, changed)
        names = sorted(why)
        version = sha[:12]
        t0 = time.time()
        try:
            deployed = deploy_services(names, version, st, why) if names else {}
        except Exception:
            git("checkout", "--quiet", "--detach", prev)
            raise
        st = read_state()
        st["history"] = (st.get("history") or [])[-49:] + [{"sha": sha, "previous_sha": prev, "services": names, "at": time.time()}]
        st["previous_sha"], st["deployed_sha"] = prev, sha
        write_state(st)
        return {"sha": sha, "previous_sha": prev, "services": names, "changed_files": changed, "reasons": why,
                "started_at": t0, "finished_at": time.time(), "versions": {n: d["version"] for n, d in deployed.items()}}


# ---------------------------------------------------------------- commands
def cmd_setup():
    if not VPY.exists():
        say("creating ops/.venv")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    subprocess.check_call([str(VPY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
    subprocess.check_call([str(VPY), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")])
    if not SPY.exists():
        say("creating ops/.venv-services")
        subprocess.check_call([sys.executable, "-m", "venv", str(SVENV)])
    subprocess.check_call([str(SPY), "-m", "pip", "install", "-q", "--upgrade", "pip", "uvicorn"])
    svcs = topo.services(ROOT)
    for n, m in svcs.items():
        if m["language"] == "python" and (m["dir"] / "requirements.txt").exists():
            subprocess.check_call([str(SPY), "-m", "pip", "install", "-q", "-r", str(m["dir"] / "requirements.txt")])
    print("\nToolchains:")
    for lang, tools in {"java": ["java", "mvn"], "go": ["go"], "dotnet": ["dotnet"], "node": ["node", "npm"]}.items():
        names = [n for n, m in svcs.items() if m["language"] == lang]
        ok = all(tool(t) for t in tools)
        print(f"  {lang:7} {'OK     ' if ok else 'MISSING'} {' + '.join(tools):12} for {len(names)} service(s): {', '.join(names)}")
    col = tool("otelcol-contrib") or tool("otelcol") or next((p for p in (HERE / "collector").glob("otelcol*") if p.suffix in ("", ".exe")), None)
    print(f"  collector {'OK ' + str(col) if col else 'not found - the Python bridge will be used (see ops/README.md)'}")


def cmd_up():
    st = read_state()
    write_state(st)
    start_collector(st)
    write_state(st)
    version = current_version()
    names = [n for n in topo.services(ROOT) if not alive(st["services"].get(n, {}).get("pid"))]
    if names:
        say(f"starting {len(names)} service(s) at {version}")
        deploy_services(names, version, st)
    st = read_state()
    st.setdefault("deployed_sha", git("rev-parse", "HEAD"))
    write_state(st)
    cmd_status()


def cmd_down():
    st = read_state()
    for n, s in st["services"].items():
        kill(s.get("sidecar_pid")); kill(s.get("pid"))
    for k in ("collector_pid", "agent_pid"):
        kill(st.get(k))
    st["services"] = {}
    write_state(st)
    say("stopped")


def cmd_status():
    st = read_state()
    print(f"deployed commit: {st.get('deployed_sha', '-')}   collector: {st.get('collector', '-')} "
          f"({'up' if alive(st.get('collector_pid')) else 'down'})")
    print(f"{'service':26} {'port':>5} {'upstream':>8}  {'version':12} {'mode':9} {'svc':4} {'sidecar':7}")
    for n, m in topo.services(ROOT).items():
        s = st["services"].get(n, {})
        print(f"{n:26} {m['port']:>5} {s.get('upstream', '-'):>8}  {s.get('version', '-'):12} {s.get('mode', '-'):9} "
              f"{'up' if alive(s.get('pid')) else 'down':4} {'up' if alive(s.get('sidecar_pid')) else 'down':7}")


def cmd_logs(name: str):
    f = LOGS / f"{name}.log"
    print(f.read_text(encoding="utf-8", errors="replace")[-6000:] if f.exists() else f"no log for {name}")
    s = LOGS / f"{name}.sidecar.log"
    if s.exists():
        print("--- sidecar ---\n" + s.read_text(encoding="utf-8", errors="replace")[-3000:])


def cmd_agent(port: int = 8099):
    """Deploy agent for CI. Exposes only: GET /health, POST /deploy, GET /deploy/<id>,
    and a relay to ChangeRadar's deployment webhook and deployment evaluation (nothing else of ChangeRadar)."""
    from aiohttp import ClientSession, web

    token = os.environ.get("OMNI_DEPLOY_TOKEN", "")
    if len(token) < 16:
        raise SystemExit("Set OMNI_DEPLOY_TOKEN (at least 16 characters) in ops/omni.env first.")
    cr = os.environ["CHANGERADAR_URL"].rstrip("/")
    jobs: dict[str, dict] = {}
    import hmac

    def authed(req) -> bool:
        return hmac.compare_digest(req.headers.get("X-Omni-Deploy-Token", ""), token)

    async def health(_):
        st = read_state()
        return web.json_response({"ok": True, "deployed_sha": st.get("deployed_sha")})

    async def deploy(req):
        if not authed(req):
            return web.json_response({"error": "forbidden"}, status=403)
        data = await req.json()
        ref = str(data.get("sha") or data.get("ref") or "")
        if not ref or any(c in ref for c in " ;&|$`\n"):
            return web.json_response({"error": "sha required"}, status=400)
        if _deploy_lock.locked():
            return web.json_response({"error": "another deployment is running"}, status=409)
        job = {"id": uuid.uuid4().hex[:12], "ref": ref, "status": "running", "started_at": time.time()}
        jobs[job["id"]] = job

        def work():
            try:
                job["result"] = deploy_ref(ref)
                job["status"] = "succeeded"
            except Exception as exc:  # build failed, unhealthy, bad sha
                job["status"], job["error"] = "failed", str(exc)[:2000]
            job["finished_at"] = time.time()
        threading.Thread(target=work, daemon=True).start()
        return web.json_response(job, status=202)

    async def job_status(req):
        if not authed(req):
            return web.json_response({"error": "forbidden"}, status=403)
        job = jobs.get(req.match_info["id"])
        return web.json_response(job) if job else web.json_response({"error": "unknown job"}, status=404)

    async def relay(req):
        tail = req.match_info["tail"]
        allowed = tail == "webhooks/deployment" or (tail.startswith("deployments/") and tail.endswith("/evaluate"))
        if not allowed or req.method != "POST":
            return web.json_response({"error": "not relayed"}, status=404)
        headers = {k: v for k, v in req.headers.items() if k.lower() in ("authorization", "x-changeradar-secret", "content-type")}
        async with ClientSession() as s:
            async with s.post(f"{cr}/api/v1/operations/{tail}", params=req.query, data=await req.read(), headers=headers) as r:
                return web.Response(status=r.status, body=await r.read(), content_type="application/json")

    app = web.Application()
    app.router.add_get("/health", health)
    app.router.add_post("/deploy", deploy)
    app.router.add_get("/deploy/{id}", job_status)
    app.router.add_route("*", "/changeradar/{tail:.*}", relay)
    say(f"deploy agent on http://127.0.0.1:{port}  (relaying to {cr})")
    web.run_app(app, host="127.0.0.1", port=port, print=None)


def main():
    load_env()
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__); return
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd != "setup" and not VPY.exists():
        raise SystemExit("Run `python ops/omni.py setup` first.")
    if cmd != "setup" and Path(sys.prefix).resolve() != VENV.resolve() and not os.environ.get("OMNI_IN_VENV"):
        raise SystemExit(subprocess.call([str(VPY), __file__, *sys.argv[1:]], env={**os.environ, "OMNI_IN_VENV": "1"}))
    if cmd == "setup":
        cmd_setup()
    elif cmd == "up":
        cmd_up()
    elif cmd == "down":
        cmd_down()
    elif cmd == "status":
        cmd_status()
    elif cmd == "deploy":
        print(json.dumps(deploy_ref(args[0] if args else "origin/main"), indent=2, default=str))
    elif cmd == "rollback":
        prev = read_state().get("previous_sha")
        if not prev:
            raise SystemExit("nothing to roll back to")
        print(json.dumps(deploy_ref(prev, fetch=False), indent=2, default=str))
    elif cmd == "agent":
        cmd_agent(int(args[0]) if args else 8099)
    elif cmd == "traffic":
        subprocess.call([str(VPY), str(HERE / "traffic.py"), *args])
    elif cmd == "logs":
        cmd_logs(args[0])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
