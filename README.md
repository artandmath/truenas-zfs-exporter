# TrueNAS ZFS Prometheus Exporter

A small Prometheus exporter that fetches ZFS pool used and free space from the TrueNAS REST API and exposes them as metrics for Grafana (or any Prometheus-compatible scraper).

## Why this exists

- **node-exporter** with `--collector.zfs` does not work in Docker on TrueNAS because mounting `/proc/spl/kstat/zfs` is too privileged for TrueNAS security.
- This exporter uses the **TrueNAS REST API** with an API key instead, so it can run in a container without special host access.
- It exposes **all pools** with `truenas_zfs_pool_used_bytes{pool="..."}` and `truenas_zfs_pool_free_bytes{pool="..."}`.

## Architecture

- The exporter runs **on the TrueNAS host** (Docker or TrueNAS Apps).
- It calls the TrueNAS API at **localhost** and serves **`/metrics`** on port **9109**.
- **Prometheus** scrapes `http://<truenas-ip>:9109/metrics`; **Grafana** uses Prometheus as a datasource.

---

## Build and run

All Docker build files live in **`truenas-zfs-exporter/`**.

### 1. Build the image

From the repo root:

```bash
cd truenas-zfs-exporter
docker build -t truenas-zfs-exporter:latest .
```

### 2. Push to Docker Hub (optional)

One-time: log in with your Docker Hub username and password (or [Personal Access Token](https://hub.docker.com/settings/security)):

```bash
docker login
```

Tag and push (replace `YOUR_DOCKERHUB_USER` with your username):

```bash
docker tag truenas-zfs-exporter:latest YOUR_DOCKERHUB_USER/truenas-zfs-exporter:latest
docker push YOUR_DOCKERHUB_USER/truenas-zfs-exporter:latest
```

TrueNAS can then pull the image; no need to copy a tar file.

### 3. Run on TrueNAS

#### Option A: Docker on the TrueNAS host

Pull and run (replace `YOUR_DOCKERHUB_USER` and set your API key):

```bash
docker pull YOUR_DOCKERHUB_USER/truenas-zfs-exporter:latest

docker run -d \
  --name truenas-zfs-exporter \
  --network host \
  -e TRUENAS_API_URL="https://127.0.0.1" \
  -e TRUENAS_API_KEY="your-api-key-here" \
  -e TRUENAS_VERIFY_SSL="false" \
  -e EXPORTER_PORT=9109 \
  --restart unless-stopped \
  YOUR_DOCKERHUB_USER/truenas-zfs-exporter:latest
```

`--network host` is required so the container can reach the TrueNAS API at `127.0.0.1`.

**View logs:**

```bash
docker logs truenas-zfs-exporter --tail 100
docker logs -f truenas-zfs-exporter
```

#### Option B: TrueNAS Apps (Install via YAML)

1. In TrueNAS: **Apps** → **Discover** → **Install via YAML** (or **Custom App** → YAML editor).
2. Paste the contents of **`truenas-zfs-exporter/truenas-app.yaml`**.
3. Edit the YAML: set your Docker Hub image and `TRUENAS_API_KEY`.
4. Deploy.

### 4. Verify metrics

On the TrueNAS host:

```bash
curl -s http://127.0.0.1:9109/metrics | head
```

You should see:

```
# HELP truenas_zfs_pool_used_bytes ZFS pool used space in bytes
# TYPE truenas_zfs_pool_used_bytes gauge
truenas_zfs_pool_used_bytes{pool="tank"} 1.234e+12
# HELP truenas_zfs_pool_free_bytes ZFS pool free/available space in bytes
# TYPE truenas_zfs_pool_free_bytes gauge
truenas_zfs_pool_free_bytes{pool="tank"} 5.678e+11
```

### 5. Configure Prometheus

Add a scrape config (e.g. in `prometheus.yml`):

```yaml
scrape_configs:
  - job_name: 'truenas-zfs'
    static_configs:
      - targets: ['<TRUENAS_IP>:9109']
```

Replace `<TRUENAS_IP>` with the TrueNAS host’s IP (or hostname). Reload Prometheus.

---

## Alternative: transfer via tar (no registry)

If you don’t use Docker Hub:

1. On your machine: `cd truenas-zfs-exporter`, then `docker build -t truenas-zfs-exporter:latest .` and `docker save truenas-zfs-exporter:latest -o truenas-zfs-exporter.tar`.
2. Copy the tar to the TrueNAS host.
3. On TrueNAS: `docker load -i /path/to/truenas-zfs-exporter.tar`, then run the same `docker run` as above (without `docker pull`).

---

## Environment variables

| Variable             | Default             | Description                                      |
|----------------------|--------------------|--------------------------------------------------|
| TRUENAS_API_URL      | `https://127.0.0.1` | Base URL of the TrueNAS API.                     |
| TRUENAS_API_KEY      | (none)             | **Required.** Bearer token from System Settings → API Keys. |
| TRUENAS_VERIFY_SSL   | `true`             | Set to `false` for self-signed certs (common for localhost). |
| EXPORTER_PORT        | `9109`             | Port the exporter listens on.                    |

---

## Updating after code changes

1. Rebuild: `cd truenas-zfs-exporter && docker build -t truenas-zfs-exporter:latest .`
2. Retag and push (if using a registry), then on TrueNAS pull and restart the container (or redeploy the app).

---

## Notes

- The exporter uses `signal.pause()` so the process stays running and the container doesn’t exit after start.
- With `--network host` or `network_mode: host`, don’t use `ports:`; the process binds to `EXPORTER_PORT` on the host.
- Do not commit your API key; set it in the UI or at runtime.
