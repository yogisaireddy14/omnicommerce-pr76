# Grafana Cloud telemetry

Services → existing OpenTelemetry sidecars → local collector → Grafana Cloud → ChangeRadar.
Business service implementations and CI/deployment webhooks retain their existing behavior.

Merge `ops/omni.env.example` with the host's existing gitignored `ops/omni.env`. Preserve all deployment keys.
Use `OMNI_TELEMETRY_BACKEND=grafana_cloud`, a stable namespace, and the actual environment. The matching
ChangeRadar source must use exactly the same namespace/environment. The production example uses
`omnicommerce` / `production`; use a separate namespace/environment for local tests. Never set all service
names to `app1`: the sidecars preserve each real service identity.

Install the pinned collector with `python ops/collector/install_grafana_collector.py`, then validate
`ops/collector/grafana-cloud.yaml` with otelcol-contrib using the environment loaded from ops/omni.env.
The installer supports Linux/Windows and verifies the official release asset's SHA256 before installation.
The Grafana config includes Basic authentication, retry and a persistent queue under gitignored ops/.state.

Sidecars send to the local `OMNI_TELEMETRY_ENDPOINT`; the collector alone uses
`GRAFANA_CLOUD_OTLP_ENDPOINT` and write credentials. Grafana mode refuses the old direct ChangeRadar bridge
as a fallback. Traces, warning/error logs, request counts, request durations and measured sidecar CPU time
are exported. CPU metrics describe the sidecar, not its upstream business process. The collector copies
resource attributes into metric labels for scoped queries.

## Existing Azure installation

Record current Git SHA, service health, runtime state and environment-file paths. Back up the production
state/environment and keep the previous telemetry scripts/collector available. Deploy ChangeRadar's reader
and verify its credentials/source mapping before changing the producer.

Validate the new collector configuration and write authentication first. Stop the old bridge before binding
the new collector to 4318. Keep native business-service processes running. Refresh sidecars gradually and
check each upstream and proxy health endpoint. Changing a sidecar's environment needs a process refresh;
a version reload does not refresh inherited environment variables. Keep deployment-agent settings intact.
If a health check fails, stop the rollout and restore the previous telemetry configuration/processes.

After cutover, send a finite set of actual requests through the gateway. Verify services, span timestamps,
metrics and source status in the intended existing Azure ChangeRadar application. Stop its direct OTLP feed
before enabling the same application's Grafana pull to avoid duplicate counts. Never copy a local test
database or local application ID into production.

Normal startup remains `python ops/omni.py up` after existing setup requirements. On Linux the processes
should be managed by the existing systemd units. Windows background launchers require extra lifecycle
verification: a PID in state does not prove a healthy endpoint, and PIDs can be recycled. Check real HTTP
health after the launcher returns. A brief proxy restart can interrupt requests; this is not a zero-downtime guarantee.
