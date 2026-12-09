#!/usr/bin/env python3
"""CI/CD steps for OmniCommerce, used by .github/workflows/deploy.yml (stdlib only, also runnable by hand).

    python ops/ci/cd.py plan <base-sha> <head-sha>     services to build -> $GITHUB_OUTPUT matrix=..., services=...
    python ops/ci/cd.py deploy <sha>                   deploy through the agent, report to ChangeRadar
    python ops/ci/cd.py verify                         after the soak: ChangeRadar evaluates; roll back if it regressed

Environment:
    OMNI_EDGE_URL              public URL of the deploy agent (the tunnel), e.g. https://xyz.trycloudflare.com
    OMNI_DEPLOY_TOKEN          deploy agent secret
    CHANGERADAR_APP_ID         OmniCommerce application id in ChangeRadar
    CHANGERADAR_INGEST_TOKEN   ChangeRadar ingestion token (crk_...): authenticates the webhook and the evaluation
    OMNI_ENV                   environment name (default production)
    SOAK_MINUTES               post-deploy window ChangeRadar compares against the window before (default 10)
    AUTO_ROLLBACK              "true" (default) rolls back when ChangeRadar says degraded/failed
    GITHUB_* / PR_NUMBER       provided by Actions; PR_NUMBER is looked up by the workflow
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "omnictl"))
import topology as topo  # noqa: E402

ROOT = topo.repo_root(HERE)
STATE = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "omni-deploy.json"


def env(name, default=None, required=False):
    v = os.environ.get(name, default)
    if required and not v:
        sys.exit(f"::error::{name} is not set (add it as a repository secret/variable)")
    return v


def call(method, url, body=None, headers=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": "omnicommerce-ci", **(headers or {})})
    for attempt in range(4):  # tunnels drop the odd request
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                return r.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            if e.code in (502, 503, 504, 530) and attempt < 3:
                time.sleep(5 * (attempt + 1)); continue
            return e.code, {"error": raw[:1000]}
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 3:
                time.sleep(5 * (attempt + 1)); continue
            return 0, {"error": str(e)}
    return 0, {"error": "unreachable"}


def out(**kv):
    f = os.environ.get("GITHUB_OUTPUT")
    for k, v in kv.items():
        line = f"{k}={v if isinstance(v, str) else json.dumps(v)}"
        print(line)
        if f:
            with open(f, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")


def summary(md: str):
    f = os.environ.get("GITHUB_STEP_SUMMARY")
    print(md)
    if f:
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(md + "\n")


def iso(ts: float | None = None) -> str:
    return datetime.fromtimestamp(ts or time.time(), timezone.utc).isoformat()


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


# ------------------------------------------------------------------ plan
def plan(base: str, head: str):
    if not base or set(base) == {"0"}:
        base = git("rev-parse", f"{head}~1")
    paths = [p for p in git("diff", "--name-only", base, head).splitlines() if p]
    why = topo.services_for_paths(ROOT, paths)
    svcs = topo.services(ROOT)
    matrix = [{"service": n, "language": svcs[n]["language"], "dir": svcs[n]["dir"].relative_to(ROOT).as_posix()} for n in sorted(why)]
    out(services=json.dumps(sorted(why)), matrix=json.dumps({"include": matrix}), any="true" if matrix else "false")
    summary("### Services in this release\n" + ("\n".join(f"- **{n}**: {'; '.join(r)}" for n, r in sorted(why.items())) or "- none (no service files changed)"))


# ------------------------------------------------------------------ ChangeRadar
def changeradar(path: str, body=None, query: str = ""):
    edge = env("OMNI_EDGE_URL", required=True).rstrip("/")
    return call("POST", f"{edge}/changeradar/{path}{query}", body,
                {"Authorization": f"Bearer {env('CHANGERADAR_INGEST_TOKEN', required=True)}"})


def report(sha: str, status: str, result: dict, started: float, finished: float, extra: dict | None = None,
           link_pr: bool = True) -> str | None:
    repo = env("GITHUB_REPOSITORY", "local/omnicommerce")
    run = f"{env('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/actions/runs/{env('GITHUB_RUN_ID', '0')}"
    pr = env("PR_NUMBER") if link_pr else None  # a rollback ships the previous release, not this PR
    body = {"application_id": env("CHANGERADAR_APP_ID", required=True), "repository": repo,
            "environment": env("OMNI_ENV", "production"), "version": sha[:12], "commit_sha": sha, "status": status,
            "deployed_by": env("GITHUB_ACTOR", "ci"), "provider": "github-actions", "pipeline_id": env("GITHUB_RUN_ID"),
            "started_at": iso(started), "finished_at": iso(finished), "strategy": "blue-green",
            "pr_number": int(pr) if pr and pr.isdigit() else None,
            "metadata": {"services": result.get("services") or [], "reasons": result.get("reasons") or {},
                         "previous_sha": result.get("previous_sha"), "run_url": run, **(extra or {})}}
    code, resp = changeradar("webhooks/deployment", body)
    if code >= 300 or code == 0:
        print(f"::warning::ChangeRadar did not accept the deployment event ({code}): {resp}")
        return None
    print(f"ChangeRadar recorded deployment {resp.get('deployment_id')} ({status})")
    return resp.get("deployment_id")


# ------------------------------------------------------------------ deploy
def run_deploy(sha: str, timeout_min: int = 25) -> dict:
    edge = env("OMNI_EDGE_URL", required=True).rstrip("/")
    h = {"X-Omni-Deploy-Token": env("OMNI_DEPLOY_TOKEN", required=True)}
    code, job = call("POST", f"{edge}/deploy", {"sha": sha}, h)
    if code == 409:
        print("another deployment is running; waiting")
        for _ in range(60):
            time.sleep(10)
            code, job = call("POST", f"{edge}/deploy", {"sha": sha}, h)
            if code != 409:
                break
    if code != 202:
        return {"status": "failed", "error": f"deploy agent refused ({code}): {job}"}
    end = time.time() + timeout_min * 60
    while time.time() < end:
        time.sleep(8)
        code, job = call("GET", f"{edge}/deploy/{job['id']}", None, h)
        if code == 200 and job.get("status") in ("succeeded", "failed"):
            return job
    return {"status": "failed", "error": "deployment timed out"}


def deploy(sha: str):
    started = time.time()
    job = run_deploy(sha)
    finished = time.time()
    result = job.get("result") or {}
    status = "succeeded" if job.get("status") == "succeeded" else "failed"
    dep_id = report(sha, status, result, started, finished, {"error": job.get("error")} if job.get("error") else None)
    STATE.write_text(json.dumps({"sha": sha, "deployment_id": dep_id, "result": result, "status": status}), encoding="utf-8")
    out(deployment_id=dep_id or "", status=status, services=json.dumps(result.get("services") or []),
        previous_sha=result.get("previous_sha") or "")
    summary(f"### Deploy {sha[:12]}: **{status}**\n- services: {', '.join(result.get('services') or []) or 'none'}\n"
            f"- ChangeRadar deployment: {dep_id or 'not recorded'}" + (f"\n- error: `{job.get('error')}`" if job.get("error") else ""))
    if status != "succeeded":
        sys.exit(1)


# ------------------------------------------------------------------ verify (+ rollback)
def verify():
    st = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    dep_id = env("DEPLOYMENT_ID") or st.get("deployment_id")
    if not dep_id:
        sys.exit("::error::no ChangeRadar deployment id to evaluate")
    soak = int(env("SOAK_MINUTES", "10"))
    code, ev = changeradar(f"deployments/{dep_id}/evaluate", None, f"?window_minutes={soak}")
    if code >= 300 or code == 0:
        sys.exit(f"::error::ChangeRadar evaluation failed ({code}): {ev}")
    verdict = ev.get("verdict")
    lines = [f"### ChangeRadar verdict after {soak} min: **{verdict}**"] + [f"- {f}" for f in ev.get("findings") or []]
    summary("\n".join(lines))
    if verdict not in ("degraded", "failed"):
        return
    prev = env("PREVIOUS_SHA") or (st.get("result") or {}).get("previous_sha")
    if env("AUTO_ROLLBACK", "true").lower() != "true" or not prev:
        sys.exit(f"::error::ChangeRadar says {verdict}; automatic rollback is off - roll back by hand")
    print(f"::warning::ChangeRadar says {verdict}: rolling back to {prev[:12]}")
    started = time.time()
    job = run_deploy(prev)
    status = "succeeded" if job.get("status") == "succeeded" else "failed"
    report(prev, status, job.get("result") or {}, started, time.time(),
           {"rollback_of": st.get("sha"), "rollback_reason": ev.get("findings") or [verdict], "rolled_back_deployment": dep_id},
           link_pr=False)
    summary(f"### Rolled back to {prev[:12]}: **{status}**\n"
            f"main still contains {st.get('sha', '')[:12]}: revert that merge (`git revert -m 1 {st.get('sha', '')[:12]}`) "
            "or fix forward, otherwise the next release ships it again.")
    sys.exit(1)  # the release failed: keep the run red


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "plan":
        plan(sys.argv[2], sys.argv[3])
    elif cmd == "deploy":
        deploy(sys.argv[2])
    elif cmd == "verify":
        verify()
    else:
        sys.exit(__doc__)
