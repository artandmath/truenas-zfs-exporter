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

A pre-built image is available on Docker Hub: **`artandmath/truenas-zfs-exporter`**. Use that in the YAML (step 3) to skip building.

To build yourself, all Docker build files live in **`truenas-zfs-exporter/`**.

### 1. Build the image

From the repo root:

```bash
cd truenas-zfs-exporter
docker build -t truenas-zfs-exporter:latest .
```

### 2. Push to Docker Hub

One-time: log in with your Docker Hub username and password (or [Personal Access Token](https://hub.docker.com/settings/security)):

```bash
docker login
```

Tag and push (replace `YOUR_DOCKERHUB_USER` with your username):

```bash
docker tag truenas-zfs-exporter:latest YOUR_DOCKERHUB_USER/truenas-zfs-exporter:latest
docker push YOUR_DOCKERHUB_USER/truenas-zfs-exporter:latest
```

### 3. Install on TrueNAS

1. In TrueNAS: **Apps** → **Discover** → **Install via YAML** (or **Custom App** → YAML editor).
2. Paste the contents of **`truenas-zfs-exporter/truenas-app.yaml`**.
3. Edit the YAML: set the image to `artandmath/truenas-zfs-exporter` (or your own if you built and pushed) and set `TRUENAS_API_KEY`.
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

Replace `<TRUENAS_IP>` with the TrueNAS host's IP (or hostname). Reload Prometheus.

---

## Environment variables

| Variable             | Default             | Description                                      |
|----------------------|--------------------|--------------------------------------------------|
| TRUENAS_API_URL      | `https://127.0.0.1` | Base URL of the TrueNAS API.                     |
| TRUENAS_API_KEY      | (none)             | **Required.** Bearer token from System Settings → API Keys. |
| TRUENAS_VERIFY_SSL   | `true`             | Set to `false` for self-signed certs (common for localhost). |
| EXPORTER_PORT        | `9109`             | Port the exporter listens on.                    |
