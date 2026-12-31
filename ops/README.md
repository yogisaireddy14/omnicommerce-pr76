# Running OmniCommerce for real: telemetry + CI/CD into ChangeRadar

This folder turns the 20 OmniCommerce services into a running system that ChangeRadar watches:

```
customers ──► api-gateway ──► services (Java, Python, Node, Go, .NET)      on your laptop
                  │  each service runs behind a sidecar that traces every call and event
                  ▼
        OpenTelemetry Collector (127.0.0.1:4318) ──OTLP/JSON──► ChangeRadar  (Observability, Incidents)

GitHub: merge PR ─► Actions: build changed services ─► deploy (via tunnel) ─► ChangeRadar webhook (Deployments)
                                                     ─► soak ─► ChangeRadar verdict ─► rollback if degraded
```

## What is real and what is simulated

| Part | How it works |
|---|---|
| Services | The real code in `services/*`, built and run with its own toolchain. |
| Calls between services | Done by each service's **sidecar** (`ops/sidecar`), from `service.json` dependencies. The scaffold services don't call each other in their own code. |
| Events | Published by the producer's sidecar to every consumer in `contracts/events/catalog.json`, with the producer's current schema. |
| Contracts | Each sidecar remembers the event schema and the response fields of its dependencies from the moment *its* service was deployed. If a provider changes shape and a consumer was not redeployed with it, the consumer fails, as in production. |
| Telemetry | Real OpenTelemetry spans and logs (W3C trace context propagated), exported by OTLP to the Collector. |
| Deployments | Real blue/green: the new version starts on a second port, is health-checked, then traffic switches, then the old process stops. |

## 1. Install on the laptop (Windows)

- Git, Python 3.11+, Java 17 + Maven, Go 1.22+, .NET 8 SDK, Node 18+.
- OpenTelemetry Collector: download `otelcol-contrib_<version>_windows_amd64.tar.gz` from
  https://github.com/open-telemetry/opentelemetry-collector-releases/releases, extract `otelcol-contrib.exe` into `ops\collector\`.
  (Without it, `omni.py` falls back to a small Python bridge: fine for a first try, not for long runs.)
- cloudflared, for the tunnel GitHub uses to reach the laptop: `winget install --id Cloudflare.cloudflared`.

If a toolchain is missing, set `OMNI_STAND_IN=1` and that language's services run as stand-ins (`omni.py status`
shows `stand-in`); their own code changes then have no effect.

## 2. Put OmniCommerce on GitHub and make a deploy checkout

```powershell
# in your OmniCommerce repo (this one), once:
git remote add origin https://github.com/<you>/omnicommerce.git
git push -u origin main
git push origin "refs/heads/pr/*:refs/heads/pr/*"      # the PR branches, if you want to open PRs from them

# the copy that runs (never edit code here; deployments check out commits in it):
git clone https://github.com/<you>/omnicommerce.git C:\omni\omnicommerce
cd C:\omni\omnicommerce
```

## 3. ChangeRadar side

1. Connect the GitHub repo in **Integrations** and analyse PRs as usual (deployments link to the PR analysis by repo + PR number).
2. **Settings → API tokens → Create token**, scope **ingest**. Copy the `crk_…` token (shown once).
3. The OmniCommerce application id: **Settings → Applications**, shown under the application name.
4. In `backend\.env`, incidents are detected automatically every `INCIDENT_AUTO_DETECT_MINUTES` (default 5). Restart the backend after changing it.

## 4. Configure and start

For the optional Cosmos bridge, install the updated `ops/requirements.txt` into `ops/.venv`, then set
`OMNI_TELEMETRY_BACKEND=cosmos`, `COSMOS_ENDPOINT`, `COSMOS_DATABASE`, `COSMOS_CONTAINER`, and
`CHANGERADAR_APP_ID` in `ops/omni.env`. The VM's managed identity needs Cosmos data-plane write and
container metadata permissions; set `AZURE_CLIENT_ID` only for a user-assigned identity. Restart the
collector to load the new configuration. Do not start it until the ChangeRadar reader is ready.

This bridge uses content-addressed OTLP requests so retries after partial writes do not create duplicates.
Identical requests are indistinguishable from retries and collapse into one. Individual OTLP records too
large for a Cosmos item are rejected. The upstream sidecars and bridge do not provide a durable local queue;
telemetry can be lost during a long outage. Cosmos retains the configured data for seven days, and reader
outages longer than that can cause loss. This bridge requires an end-to-end test before production use.

Create `ops\omni.env` (git-ignored; never commit it):

```
CHANGERADAR_URL=http://127.0.0.1:8000
CHANGERADAR_APP_ID=<application id>
CHANGERADAR_INGEST_TOKEN=crk_...
OMNI_DEPLOY_TOKEN=<any random string, 32+ characters>
```

```powershell
python ops\omni.py setup          # venvs + dependencies, shows which toolchains were found
python ops\omni.py up             # builds and starts 20 services + sidecars + collector (first run: several minutes)
python ops\omni.py status
python ops\omni.py traffic --rps 3     # leave running in its own window: ChangeRadar needs live traffic
```

After a minute, ChangeRadar's header shows **Telemetry live** and **Observability** fills in.
Ports: services 8101–8120 (sidecars, what callers use), 9101–10120 (the services themselves), collector 4318, agent 8099.

## 5. Let GitHub deploy

Two more windows:

```powershell
python ops\omni.py agent                              # deploy agent on 127.0.0.1:8099
cloudflared tunnel --url http://127.0.0.1:8099        # prints https://<random>.trycloudflare.com
```

The tunnel exposes **only** the agent: `POST /deploy` (needs `OMNI_DEPLOY_TOKEN`) and a relay to two ChangeRadar
endpoints (deployment webhook and deployment evaluation, which need the ingest token). Nothing else of ChangeRadar is reachable.
The quick-tunnel URL changes every time cloudflared restarts: update the secret when it does (a named Cloudflare tunnel or an ngrok static domain avoids that).

In GitHub: **Settings → Secrets and variables → Actions**

| Kind | Name | Value |
|---|---|---|
| Secret | `OMNI_EDGE_URL` | the `https://….trycloudflare.com` URL |
| Secret | `OMNI_DEPLOY_TOKEN` | same as in `omni.env` |
| Secret | `CHANGERADAR_INGEST_TOKEN` | the `crk_…` token |
| Variable | `CHANGERADAR_APP_ID` | the application id |
| Variable | `SOAK_MINUTES` | optional, default 10 |
| Variable | `AUTO_ROLLBACK` | optional, default `true` |

## 6. Try it

Merge a PR into `main` (for example `pr/306-…`, which removes `trackingNumber` from `ShipmentCreated`). Then:

1. **Actions → release**: plan shows `shipping-service (producer of ShipmentCreated)`, builds it, deploys it.
2. **ChangeRadar → Deployments**: the release appears, linked to PR #306.
3. **Observability**: the five consumers ChangeRadar predicted start failing (`cannot process ShipmentCreated: missing trackingNumber`).
4. **Incidents**: opened automatically within a few minutes, classified as a deployment regression of that release.
5. After the soak, ChangeRadar's verdict is **degraded** and the pipeline rolls back automatically.
6. `main` still contains the change: revert the merge (`git revert -m 1 <merge sha>`) or fix forward, or the next release ships it again.

A harmless PR (for example `pr/314-…`, an internal refactor) ends with verdict **healthy**.

## Commands

```
python ops\omni.py status | logs <service> | deploy <git-ref> | rollback | down
```

Logs are in `ops\.state\logs\` (`<service>.log`, `<service>.sidecar.log`, `<service>.build.log`, `collector.log`).

## Troubleshooting

- **Nothing in ChangeRadar**: `ops\.state\logs\collector.log`. A 401 means the ingest token is wrong; a 404 means the application id is wrong.
- **A service stays down**: `python ops\omni.py logs <service>`, and `<service>.build.log` for build errors.
- **Deploy fails in Actions with 403**: `OMNI_DEPLOY_TOKEN` differs. With 530/502: the tunnel or the agent is not running, or the URL changed.
- **Verdict `insufficient_data`**: there was no traffic before or after the deploy; keep `omni.py traffic` running.
- **Windows Firewall prompts** when services start: allow on private networks (everything listens on 127.0.0.1 except some Node scaffolds).
