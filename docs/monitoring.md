# Monitoring

[kubernetes/monitoring.yaml](../kubernetes/monitoring.yaml) deploys Grafana, Prometheus, kube-state-metrics, one Tailscale Serve proxy and the worker battery readers. Apply it explicitly; node bootstrap only installs the default namespace policy. The manifest owns image versions and digests, resource limits, retention, provisioning, Serve configuration and workload permissions.

## Terminal status

Run from the operator computer for a snapshot that works without Grafana or Prometheus:

```bash
./guaranine status
```

The command shows Guaranine-tagged Tailscale devices, Kubernetes node readiness and pressure, Deployment/StatefulSet/DaemonSet readiness, unhealthy or terminating Pods with scheduling errors, and PVC bindings with their storage nodes. A bound local volume on an unavailable node is flagged explicitly. Completed Pods and workloads intentionally set to zero replicas are shown without being treated as failures. Peer presence is informational for sleeping readers and stopped application gateways; an offline display kiosk needs attention.

The Nodes table shows model, role, readiness and each worker's battery percentage and charging state, for example `BAT0: 82% Charging`. The model comes from host DMI; Lenovo's descriptive product version is used instead of its short product code. Missing DMI reports `Unknown`; an unreachable reader reports `Unavailable`. Node condition messages appear below the table instead of in a Detail column. Multiple batteries are listed separately; a removed battery, missing capacity value and no battery are distinguished. Peripheral batteries are excluded. Offline nodes, absent reader Pods, access errors and read timeouts show battery `Unavailable`, which makes the overall result need attention. The controller has no laptop model or battery check. Readings are current snapshots, not cached values or battery-health estimates.

The `battery-status` DaemonSet runs a pinned upstream BusyBox `sleep` on each Linux worker. `status` uses `kubectl exec` to read the kernel's DMI and power-supply sysfs through those existing Pods, with eight parallel reads at most and ten seconds per read. The reader has no service-account token, network port, host mount or privileged namespace, runs as non-root with a read-only root filesystem and dropped capabilities, and inherits the monitoring namespace's deny policies. No SSH key or battery daemon is installed on the host. The caller needs access to `pods/exec` in `monitoring`; the fixed command only reads model and battery files.

It also checks Grafana's HTTPS health endpoint using the URL in the monitoring manifest. Each network check has a timeout, and unavailable checks leave the independent checks running. It returns exit code `0` when the checks pass or `1` for unhealthy or unknown status. It reads Kubernetes, battery files and local Tailscale state without changing workload configuration or requiring a Tailscale API token, SSH access, or Grafana credentials. Normal kubectl context selection applies; an explicit `GUARANINE_OPERATOR_DIR` selects that directory's kubeconfig.

This is a current health snapshot, without the dashboard's historical CPU, memory or disk-usage charts. If the Kubernetes API is down, node, workload and storage health is reported as unknown while Tailscale presence and Grafana availability are still checked. Tailscale presence does not prove an application or the Pi's browser is working.

## Open Grafana

Connect to Tailscale and open <https://monitoring.tail3a78b9.ts.net>. Log in as `admin`. Read the generated password locally:

```bash
cat "${GUARANINE_OPERATOR_DIR:-$HOME/.local/state/guaranine-kairos}/monitoring/admin-password"
```

The home **Guaranine** dashboard (`/d/guaranine`, `overview.json`) displays a frameless, transparent unified **Cluster Fleet + Tailscale Topology Mesh** panel (`mode: "net-topology"`, `h: 11`) alongside a compact **Events** feed panel (`y: 11`, `w: 4`, `h: 7`), both powered by the declarative custom panel plugin `guaranine-cluster-cards`, mounted read-only via `subPath` from the `grafana-cluster-cards` ConfigMap under `/var/lib/grafana/plugins/guaranine-cluster-cards` and permitted via `allow_loading_unsigned_plugins = guaranine-cluster-cards` in `grafana.ini`. The top band separates external and cloud infrastructure—a dashed **Public Edge** pill (`ens3` rate and exposed Service/Ingress count), a dashed **`CLOUD · OVH BHS5`** zone framing the live `controlplane` nested card, a rectangular **Tailscale** switch/router chassis (`ts0` rate, `online/total` peer count, and per-peer port LED strip; muted when a single non-controller peer is offline, caution on drops or 2+ offline, danger when the controlplane or half+ of peers are down), and the **`grafana-pi`** kiosk pill—above a full-width dashed trust boundary dividing `PUBLIC / CLOUD / TAILNET` from `HOME COMPUTE · TAILNET-ONLY`. Curved Bézier links scaled by node network throughput fan from the Tailscale switch to proportional home compute worker cards containing 100%-fill equal-area nested pod boxes, using dark-cockpit styling that keeps healthy nodes and pods muted neutral and highlights only caution (`>= 70%` utilization, `Pending`, or restarts) and danger (`Offline`, `Failed`/`Unknown`, or `>= 85%`) states with exact severity corner radii (`6px` nominal, `4px` caution, `0px` danger). Each host header shows the node name, unlabeled inline CPU/RAM/disk/I/O progress bars, and pod-count chip in one row; each pod box overlays its name directly over four stacked full-bleed background progress bars (CPU, memory, disk I/O, network I/O), scaling CPU and memory against the pod's container limit (or host capacity when unset) and disk/network I/O against fixed reference scales (`50 MiB/s` and `100 Mbit/s`), with hover tooltips and click-to-modal drill-down. Targets `A`–`V` query kube-state-metrics, cAdvisor, and `grafana-pi` probe metrics via the provisioned Prometheus datasource (with `R`–`V` adding exposed services, ingresses, controlplane `ens3`/`tailscale0` rates, `grafana-pi` status, and node network drops/errors). Below it, the narrow **Events** panel (range targets `A`–`H`) lists single-line node outage/recovery, pod restart, abnormal phase, host resource threshold, and scrape target transitions with full details shown in a body-portaled tooltip anchored outside the panel. A bottom **Weekly Report** placeholder panel (`mode: "weekly-report"`, `y: 18`, `h: 3`) reserves space for the latest weekly summary and PDF link on each domain dashboard once automated report publishing is connected. A separate private top-level **Health** dashboard (`/d/health`, direct `admin` Admin and `grafana-pi` View ACLs, anonymous `401`) renders Weight & BMI, Workouts, Sleep, Productivity Estimation, and a bottom Weekly Report placeholder from private `pos-inline-csv` inputs with no personal health data stored in Git or Prometheus. A separate private top-level **Long-Term Goals** dashboard (`/d/long-term-goals`, direct `admin` Admin and `grafana-pi` View ACLs, anonymous `401`) uses `goals-calendar` (full-month 12+ month timeline distinguishing guaranteed vs planned milestones), `goals-parking-lot` (color-coded emoji grid with a universal lock badge for unmet prerequisites), and a bottom `weekly-report` panel with no personal goal data in Git or Prometheus. A separate private top-level **Finance** dashboard (`/d/finance`, direct `admin` Admin and `grafana-pi` View ACLs, anonymous `401`) uses private `pos-inline-csv` inputs for consolidated Expenses (categories, subscriptions, and cloud/AI quotas), Yearly Expenditure & Forecast, and Spend-Cap Guardrails (`finance-expenses`, `finance-yearly-forecast`, `finance-spend-caps`) with no personal finance data in Git or Prometheus. A separate private top-level **Online Personality** dashboard (`/d/online-personality`, direct `admin` Admin and `grafana-pi` View ACLs, anonymous `401`) uses private `pos-inline-csv` inputs for multi-channel social scorecards (`social-channels`), interactive audience/reach trajectory with Damped Holt extrapolation (`social-growth`), shipped repositories/content plus brand and web hygiene (`social-footprint`), and a bottom `weekly-report` bar with no personal account data in Git or Prometheus. This setup does not collect logs or configure alert delivery. Grafana's Explore page can query Prometheus directly.

The companion `OVH Cloud` dashboard (`/d/guaranine-ovh`, linked in the top dashboard bar) shows the `BHS5` controller status, uptime, `d2-2` CPU/RAM/disk capacity bars, and a static catalog CAD billing table with a sum footer. It uses Prometheus and published catalog data, with cloud credentials kept outside the cluster. The charts express CPU use, CPU pressure, memory, network utilization, disk usage and I/O pressure as percentages. Memory uses the controller's reported RAM capacity, and disk usage uses each filesystem's capacity. I/O pressure on the right axis is the percentage of time at least one task is waiting on I/O. The `ens3` and `tailscale0` receive and transmit rates use the same advertised 100 Mbit/s reference, and their traffic overlaps. [OVHcloud Public Cloud catalog](https://www.ovhcloud.com/en-ca/public-cloud/prices/#discovery)

The companion `Symphony` dashboard (`/d/guaranine-symphony`, linked in the top dashboard bar) displays metrics from the `symphony` Prometheus scrape job targeting `symphony.symphony.svc.cluster.local:8081` (`/metrics`) alongside cAdvisor pod CPU/memory series. It covers coordinator and dispatch health, Codex quota windows, lifecycle phase counts, task rework and CI outcomes, execution stage and coordinator turn latencies, PVC disk usage, token usage and provider-reported USD spend, pushes to `main`, and deployments. Its **Metric Coverage** table surfaces `symphony_metric_available` so uncollected fields—such as Codex ChatGPT subscription USD spend or worker/review telemetry before runs record them—appear explicitly as `Unavailable` rather than zero-filled.

Serve provides tailnet-only HTTPS with an automatically managed certificate. MagicDNS and HTTPS certificates must be enabled for the tailnet. Grafana verifies this hostname and sets Secure, SameSite strict cookies. The proxy is named `monitoring`; changing the tailnet suffix also requires updating Grafana's domain and root URL in the manifest. The [tailnet policy](security.md#tailnet-policy) controls who can connect.

The proxy reads its native Serve JSON from a whole-directory ConfigMap mount using `TS_SERVE_CONFIG`; Tailscale watches and reapplies changes. It runs in userspace without a TUN device, added capabilities, host networking or an operator. No NodePort, public ingress or custom DNS server is installed. The physical LAN firewall stays unchanged.

## Personal Operating System

The native **Personal Operating System · TV** and **Personal Operating System · Monitor** dashboards live at Grafana's top level (no folder):

- [TV view](https://monitoring.tail3a78b9.ts.net/d/personal-os-tv?orgId=1&kiosk&theme=dark), composed for 1920×1080.
- [Monitor view](https://monitoring.tail3a78b9.ts.net/d/personal-os-monitor?orgId=1&kiosk&theme=dark), composed for 1440×900.

Both use the same attention queries and existing `prometheus` datasource. TV adds space, source detail and a seven-day restart estimate table. They do not change the home dashboard, existing dashboards or Pi configuration. Remove `kiosk` from either URL to use Grafana's normal navigation.

The dashboard opens directly on detailed exceptions, without a separate summary strip. The current-fault table covers active Deployment/StatefulSet/DaemonSet replica gaps, non-ready nodes, node pressure, pending PVCs and unavailable expected telemetry feeds. The seven-day timeline groups workloads by namespace, retains intermittent/recovered faults and restart activity, and omits currently inactive/deleted workloads and services with no observed faults. Five-minute display buckets retain the worst sampled state; readiness checks and restart counters are not application probes or a complete event log. History is limited by Prometheus retention and pod lifetime.

Resource lines show only resources that reached a warning during the last 24 hours. The declared warning/critical thresholds are CPU and RAM **80/95%**, mounted disk **75/90%**, and I/O wait **10/25%**. These are dashboard attention settings, not alert rules. CPU and I/O use five-minute rates. Disk reports the fullest observed mounted block filesystem per node; the Pi uses its root filesystem. Healthy segments use quiet green, warnings amber and critical readings red; metric identity uses line patterns and hover labels. No forecasts are fabricated. Failed scrapes and samples older than 90 seconds are excluded from current readings. Missing data stays unavailable; a blank exception result only indicates no detected exceptions when collection is current.

### Private source gaps

Both **Personal Operating System** dashboards are restricted via explicit per-dashboard permissions to owner `admin` (Admin permission) and `grafana-pi` (View permission), with no generic Viewer or Editor role grants. On 2026-12-28, the former `personal-operating-system` folder was emptied and removed while preserving those direct ACLs on both top-level dashboards; `grafana-pi` remained view-only and anonymous requests returned 401. Public sharing was not enabled. Recheck access before any private update; the Grafana server administrator retains inherent access.

**Embedded dashboard snapshots are private to the restricted dashboard audience, not a private datasource.** The existing Viewer can still query shared Prometheus directly. Never publish personal values into that datasource, add them to Git, create public snapshots or widen dashboard permissions. Other private feeds require an independently verified query boundary before live ingestion.

The owner can update Finance using [the aggregate-only publisher](../scripts/update-pos-finance.py) from the authorized operator machine. Supply JSON through stdin (not command-line arguments), with fields `period_start`, `period_end` (ISO dates), `currency` (single ISO currency), `coverage` (partial or complete), `source_as_of` (timezone-aware ISO timestamp or null), and `categories` (list of broad `category` and nonnegative decimal `amount` objects). The publisher rejects other fields, excludes zero values, rechecks the top-level placement, explicit per-dashboard permissions and both accounts, and updates both existing Finance panels by optimistic dashboard version. The native Grafana donut sits in the left half of the lower dashboard area, with an exact amounts-and-percentages legend, classified total, currency, period, coverage and freshness. The six remaining responsibility panels form two compact columns to its right; the operational top row is unchanged. Each posted snapshot is a single CSV row embedded in a dashboard query, not a live bank feed. Only aggregated posted expenses are supported; transfers, income and uncertain categories are excluded before publishing. No real values are written to local files, Git, Prometheus or script output. The blank built-in TestData datasource (UID `pos-inline-csv`, type `grafana-testdata-datasource`, name `Personal OS inline values`, proxy access, not default, empty `jsonData`) processes only caller-supplied inline CSV; it stores no account or category values and does not grant any access to the restricted dashboards. The publisher verifies the blank config, non-debug Grafana logging, disabled data-proxy logging, anonymous denial, owner/Viewer permissions and actual query results without displaying them. The datasource can be recreated from those data-free properties if Grafana is restored. Do not pass raw transactions, account IDs or credentials; remove public sharing before publishing.

Learning & career, Executive assistant/today, Strategy, Health & coaching, Technology, Relationships and Safety & security explicitly report unavailable feeds. Linear remains the source of truth for task deadlines/actions; calendar commitments, goal milestones, relationship follow-ups and audit/restore evidence have no verified private dashboard ingestion. RunnerUp/openScale observations are not linked, sleep ingestion is unverified, and no live personal finance feed is connected. Existing spend caches are not exposed by this deployment. Unavailable does not mean zero, healthy or complete.

For future live feeds, use an owner/authorized-TV-only query boundary, such as a separately restricted Grafana organization with a private datasource. Preserve source timestamps and freshness. Once safely ingested, render nightly sleep and weekly audit snapshots as discrete bars, weigh-ins as unconnected dots, and budget overruns and upcoming payments as separate exceptions. Sleep colors require evidence-backed or user-configured thresholds. No private values, thresholds or demo categories are committed here.

### Scoped import and rollback

The two [dashboard JSON definitions](../kubernetes/dashboards/) are data-free templates saved through the authenticated Grafana API and persist on Grafana's existing PVC. A template reimport replaces the embedded Finance snapshot with its unavailable placeholder; republish the aggregate through the protected updater when appropriate. They are not mounted by the file provisioner. To reproduce or update just these dashboards, run from the repository root with the existing protected owner password; the code keeps it in memory and uses optimistic dashboard versions:

```bash
uv run --quiet --no-project --with-requirements requirements.txt python - <<'PY'
import base64
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

base = 'https://monitoring.tail3a78b9.ts.net'
state = Path(os.environ.get('GUARANINE_OPERATOR_DIR', Path.home() / '.local/state/guaranine-kairos'))
password = (state / 'monitoring/admin-password').read_text().strip()
auth = 'Basic ' + base64.b64encode(('admin:' + password).encode()).decode()

def api(path, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    request = Request(base + path, body, headers={
        'Authorization': auth, 'Content-Type': 'application/json',
    })
    with urlopen(request, timeout=60) as response:
        return json.load(response)

for uid in ('personal-os-tv', 'personal-os-monitor'):
    dashboard = json.loads(Path('kubernetes/dashboards', uid + '.json').read_text())
    try:
        current = api('/api/dashboards/uid/' + uid)
        assert not current['meta'].get('folderUid')
        assert current['dashboard']['title'] == dashboard['title']
        dashboard.update(id=current['dashboard']['id'], version=current['dashboard']['version'])
    except HTTPError as error:
        if error.code != 404:
            raise
    result = api('/api/dashboards/db', {
        'dashboard': dashboard, 'folderId': 0, 'folderUid': '', 'overwrite': False,
    })
    print(base + result['url'])
PY
```

After import, verify both UIDs, explicit per-dashboard permissions (`admin` Admin, `grafana-pi` View) and all panel queries as the owner and existing TV Viewer through the HTTPS endpoint, and check that anonymous dashboard/query access still fails. On 2026-12-24, authenticated login, both dashboard routes, saved definitions and all panel queries passed those API/HTTP checks; original dashboards and preferences were unchanged. Browser rendering, text-panel icon sanitization and physical readability at the two target resolutions could not be verified because no browser surface was available.

Rollback deletes only `/api/dashboards/uid/personal-os-tv` and `/api/dashboards/uid/personal-os-monitor` with authenticated HTTP `DELETE`. Reimporting the version-controlled JSON restores them. No Kubernetes apply, service restart, cluster reconciliation or datasource/alert change is required for import or rollback. Restoring Grafana after loss of its PVC still follows the storage guidance below.

## Permissions and traffic

The namespace enforces restricted Pod Security. All containers run as non-root, drop capabilities, refuse privilege escalation and use read-only root filesystems. Grafana has no mounted Kubernetes token. Its admin password and encryption key come from a Kubernetes Secret, generated outside Git in protected operator storage.

The proxy's ServiceAccount can only get, update and patch the precreated `monitoring-tailscale` Secret. It cannot create or list Secrets or read Grafana credentials. A one-use tagged auth key seeds that Secret during enrollment; Tailscale removes it after login and stores its persistent identity there. Recreating the proxy pod preserves its tailnet address and name. Retain this Secret with the controller's encrypted K3s backup. Losing it requires retiring the old tailnet device and enrolling a replacement. Local proxy volumes are disposable caches and sockets.

NetworkPolicy denies ingress and egress by default. Battery readers have no network exceptions apart from the namespace's shared DNS rule. The other exceptions are:

| Source | Destination | Access |
| --- | --- | --- |
| Monitoring pods | Cluster DNS | TCP/UDP 53 |
| Serve proxy | Grafana | TCP 3000 |
| Serve proxy | Kubernetes API | HTTPS through the cluster service or Tailscale TCP 6443 |
| Serve proxy | Public internet | TCP 443 and UDP for Tailscale control, relays, peer connections and certificate issuance |
| Grafana | Prometheus | TCP 9090 |
| Prometheus | kube-state-metrics | TCP 8080 |
| Prometheus and kube-state-metrics | Kubernetes API | HTTPS through the cluster service or Tailscale TCP 6443 |
| Prometheus | Tailscale node addresses | HTTPS TCP 10250 |
| Prometheus | Standalone Grafana Pi Tailscale address | TCP 9100 |
| Prometheus | Symphony pod (symphony namespace) | TCP 8081 |

The Services are ClusterIP only. Grafana accepts pod traffic only from the Serve proxy. Grafana, Prometheus and kube-state-metrics have no general internet access. The proxy's internet exception allows any public endpoint on the listed protocols; standard NetworkPolicy does not restrict this to Tailscale domain names. Its other private destinations are limited to DNS, Grafana and the Kubernetes API. Grafana disables signup, anonymous access, telemetry, update checks, plugin installation and its unauthenticated metrics endpoint; it enables a Content Security Policy.

Prometheus discovers nodes and reads `nodes/metrics`. It does not receive `nodes/proxy`, which can authorize container execution. Kubelet certificates are verified against the cluster CA, including their Tailscale IP SANs. Node discovery keeps only Tailscale addresses. Kube-state-metrics can list/watch the workload and volume types it exports, including pods, but cannot read Secrets, ConfigMaps or RBAC objects or change resources. Network permissions do not replace these API permissions. The [networking guide](security.md) owns host firewall and tailnet policy changes.

## Storage and reapplication

Grafana's `grafana` PVC uses [automatic storage provisioning](storage.md) (the default `openebs-hostpath` class with `WaitForFirstConsumer` and `Retain`). OpenEBS creates a retained local volume under `/usr/local/openebs/local/pvc-<claim-uid>` on the worker that first schedules Grafana, and kubelet applies `fsGroup: 472` (`UID:GID 472:472`) for Grafana's database, users and saved dashboards. No hardcoded worker hostname or manual directory preparation is required.

Prometheus uses a disk-backed `emptyDir` limited to 10 GiB. It can restart on another worker without a PVC; replacing its pod starts a new metrics history. Its age/size retention limits still apply while the pod exists. The former `prometheus` PVC and `monitoring-prometheus` PV are no longer declared or consumed. Applying without pruning leaves existing copies and their old history intact for recovery; do not remove them as part of this update.

Follow [Optional monitoring](../SETUP.md#optional-monitoring) for a fresh deployment. Reapply public configuration with `kubectl apply -f kubernetes/monitoring.yaml`; the state Secret declaration preserves Tailscale-managed data. Grafana's file mounts and Prometheus do not automatically reload ConfigMaps: restart the affected deployment after changing them. Serve watches its own configuration. Keep the proxy at one replica with the `Recreate` strategy so two pods never share its identity concurrently. Its readiness probe checks for a tailnet address; liveness checks the local listener so a WAN outage does not trigger restarts. The admin-password file seeds a new database only; changing it does not reset an existing Grafana account. Preserve `secret-key` with the database.

Grafana enables SQLite write-ahead logging so dashboard reads can proceed during writes. Its health probes allow brief storage delays, with the upstream Grafana chart's 30-second liveness timeout and ten-failure threshold; readiness still removes an unhealthy instance from service. This avoids the former one-second liveness deadline turning database contention into repeated forced restarts.

Once bound, Grafana's local volume locks the pod to that worker; Grafana is unavailable while that laptop is offline. Its volume capacity is a scheduling declaration, not a filesystem quota. Prometheus prunes by its configured age or size, whichever comes first, and needs free disk space for its WAL and temporary blocks. Back up the private files and Grafana data separately from the controller's K3s backup; stop Grafana briefly for a consistent database copy. Temporary metrics are not a backup.

To move Grafana to another worker, stop its deployment and fence an unreachable old worker first. Delete the `grafana` PVC (its `Retain` policy leaves the old directory intact), recreate the claim and bind it on the target worker, copy the database directory with `472:472` ownership preserved into the new OpenEBS volume directory, and scale Grafana back up. Do not delete the monitoring namespace as an update procedure. Controller replacement uses the normal [cloud restore procedure](operations.md#restore-on-another-cloud-vm).

## Check collection

The `grafana-pi` scrape job collects Node Exporter metrics from the standalone display. Its target address and egress exception live in [the monitoring manifest](../kubernetes/monitoring.yaml). These metrics are separate from Kubernetes node discovery. Query `up{job="grafana-pi"}` in Explore to check collection; it becomes available after the Pi boots.

```bash
kubectl -n monitoring get pods,pvc
kubectl -n monitoring logs deployment/monitoring-proxy --tail=30
kubectl -n monitoring logs deployment/prometheus --tail=30
kubectl -n monitoring logs deployment/kube-state-metrics --tail=30
```

For scrape errors, temporarily forward `service/prometheus` to operator loopback on port 9090 and inspect <http://127.0.0.1:9090/targets>. Both nodes' cAdvisor targets and kube-state-metrics should be up. Do not expose this unauthenticated Prometheus endpoint beyond loopback.

Verified on 2026-11-13: all four deployments became Ready, all four Prometheus targets were up, and all eight dashboard queries returned data. Trusted HTTPS, the existing Grafana login and Secure/HttpOnly/SameSite cookies worked; anonymous dashboard access returned 401. Reapplication and proxy replacement preserved its tailnet identity, with the enrollment key removed and Funnel unavailable. Grafana reused its database and Prometheus retained earlier samples after pod replacement. Live probes confirmed permitted backend/API/HTTPS access for the proxy and denied Prometheus, exporter, kubelet and public HTTP access. A probe on the controller could not reach monitoring services or proxy health directly from another namespace. Earlier Grafana probes also confirmed its permitted Prometheus/DNS access and denied API, kubelet, exporter and public-internet access. Full OS reboot persistence was not tested.

The components and permissions follow [Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/), [Prometheus Kubernetes discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config), [Kubernetes kubelet authorization](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/), and [Tailscale container configuration](https://tailscale.com/docs/features/containers/docker/docker-params).

## Raspberry Pi dashboard display

The Ethernet-connected Pi 2 Model B runs a dedicated native display session, independently of Kubernetes. [The OS profile](../kiosk/config.yaml) owns its users, browser supervision, screen settings, first-boot updates and service configuration. [The asset pins](../kiosk/versions.json) own the Raspberry Pi OS 32-bit image and prebuilt ARM binaries. [Setup](../SETUP.md#raspberry-pi-dashboard-display) owns the boot instructions; [security](security.md) owns enrollment, private media and network access.

The session starts Chromium through the upstream Grafana Kiosk utility and opens the existing Guaranine dashboard using the `grafana-pi` Viewer account. Openbox keeps the desktop running across browser restarts; each new desktop session starts the browser service with its current display credentials. The browser restarts hourly to renew login and recover accumulated or stuck state. Grafana Kiosk has no page-health watchdog, so a failed login can remain until that restart. The display user has no sudo access; the separate `guaranine` account accepts the operator's SSH key.

The protected operator directory's `kiosk/` contains the prepared image, individual device record, Viewer password, pinned SSH configuration and preparation logs. It is outside the checkout. Use its native SSH configuration after boot:

```bash
operator_dir="${GUARANINE_OPERATOR_DIR:-$HOME/.local/state/guaranine-kairos}"
ssh -F "$operator_dir/kiosk/ssh_config" grafana-pi
```

Back up that protected directory. The [card recovery command](../SETUP.md#raspberry-pi-dashboard-display) requires `grafana-pi.img` and its `prepared-image.json` size/checksum record, both operator-owned with private permissions. It restores the saved image as-is, including the existing Tailscale identity, SSH host key and Viewer credentials; keep that identity registered and the Viewer account valid. It needs no fresh enrollment key or cluster API connection. Refresh the prepared image and its checksum together when changing the kiosk profile; the command does not rebuild it from source.

Restart the display session with `sudo systemctl restart lightdm`. Check the connection and metric services with `sudo systemctl status tailscaled guaranine-tailscale guaranine-node-exporter`. Inspect browser logs with `sudo journalctl _UID=1000 _SYSTEMD_USER_UNIT=guaranine-kiosk.service --no-pager -n 50`. If first boot has not reached the display, inspect `sudo systemctl status cloud-final` for update progress. Plymouth's wait service is masked so it cannot block that initialization stage. A complete OS hang still needs a local power cycle. The Pi automatically resumes the installed setup after power returns; the monitor must also be powered on and using the correct HDMI input.

OS and browser updates run during first boot. Later OS/browser updates and upgrades of the pinned standalone binaries require operator maintenance; no unattended updater is configured.

Software checks on 2026-11-15 verified upstream image/binary checksums, the recovery filesystem and public file permissions, boot/root partition readback, private cloud-init schema and ARM utilities under Cortex-A7 emulation. Packet tests cover IPv4/IPv6 LAN isolation, late SLAAC prefixes, DNS, tailnet SSH/metrics, marked encrypted transport and interface down/up. Tailnet policy validation passed.

Physical checks the same day verified first-boot updates, automatic Viewer login and dashboard rendering. A controlled reboot loaded the updated kernel, restarted the display and monitoring services, and preserved the Tailscale identity; Prometheus reported `up{job="grafana-pi"}=1` afterward. Chromium allowed only the Grafana HTTPS host, rejecting other sites, plain HTTP and subdomains using its [documented URL filter format](https://www.chromium.org/administrators/url-blocklist-filter-format/). No undervoltage flags were recorded during boot, updates or reboot.

Two accelerated 90-second browser-service runtime expiries preserved the desktop session, and killing Chromium recovered automatically to the dashboard. The normal one-hour interval was restored. Network/Grafana outage and hard-power-loss recovery, detailed monitor readability and the 48-hour stability test remain pending.
