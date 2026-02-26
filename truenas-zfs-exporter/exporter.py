#!/usr/bin/env python3
"""
TrueNAS ZFS pool exporter for Prometheus.
Fetches pool/dataset used and free space from the TrueNAS REST API and exposes /metrics.
"""
import os
import re
import signal
import logging
from urllib.parse import urljoin

import requests
from prometheus_client import start_http_server, Gauge, REGISTRY

LOG = logging.getLogger(__name__)

# Prometheus gauges
POOL_USED_BYTES = Gauge(
    "truenas_zfs_pool_used_bytes",
    "ZFS pool used space in bytes",
    ["pool"],
)
POOL_FREE_BYTES = Gauge(
    "truenas_zfs_pool_free_bytes",
    "ZFS pool free/available space in bytes",
    ["pool"],
)

# Config from environment
TRUENAS_API_URL = os.environ.get("TRUENAS_API_URL", "https://127.0.0.1").rstrip("/")
TRUENAS_API_KEY = os.environ.get("TRUENAS_API_KEY", "")
VERIFY_SSL = os.environ.get("TRUENAS_VERIFY_SSL", "true").lower() in ("1", "true", "yes")
LISTEN_PORT = int(os.environ.get("EXPORTER_PORT", "9109"))


def _parse_size(value) -> int | None:
    """Parse API size value: can be int, or dict with value/parsed."""
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, dict):
        v = value.get("parsed") or value.get("value")
        if v is not None and isinstance(v, (int, float)):
            return int(v)
        if isinstance(v, str):
            return _parse_human_size(v)
        return None
    if isinstance(value, str):
        return _parse_human_size(value)
    return None


def _parse_human_size(s: str) -> int | None:
    """Parse human size like '1.2G' or '123' (bytes)."""
    s = (s or "").strip()
    if not s:
        return None
    m = re.match(r"^([\d.]+)\s*([KMGTPE]?)$", s.upper())
    if not m:
        try:
            return int(s)
        except ValueError:
            return None
    num = float(m.group(1))
    unit = (m.group(2) or "").strip()
    mult = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4, "P": 1024**5, "E": 1024**6}
    return int(num * mult.get(unit, 1))


def _fetch_datasets() -> list[dict]:
    """GET /api/v2.0/pool/dataset and return list of dataset objects."""
    url = urljoin(TRUENAS_API_URL + "/", "api/v2.0/pool/dataset")
    headers = {"Authorization": f"Bearer {TRUENAS_API_KEY}"}
    r = requests.get(
        url,
        headers=headers,
        timeout=30,
        verify=VERIFY_SSL,
    )
    r.raise_for_status()
    data = r.json()
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "data" in data:
        return data["data"]
    return []


def _is_top_level_pool(dataset_id: str) -> bool:
    """True if this is a pool root (no slash in id)."""
    return isinstance(dataset_id, str) and "/" not in dataset_id.strip()


def collect():
    """Fetch TrueNAS datasets and update Prometheus gauges. Only top-level pools."""
    if not TRUENAS_API_KEY:
        LOG.warning("TRUENAS_API_KEY not set; metrics will be empty")
        return
    try:
        datasets = _fetch_datasets()
    except requests.RequestException as e:
        LOG.exception("Failed to fetch datasets: %s", e)
        return
    for ds in datasets:
        did = ds.get("id") or ds.get("name")
        if not _is_top_level_pool(did):
            continue
        pool = str(did).strip()
        used = _parse_size(ds.get("used"))
        available = _parse_size(ds.get("available"))
        if used is not None:
            POOL_USED_BYTES.labels(pool=pool).set(used)
        if available is not None:
            POOL_FREE_BYTES.labels(pool=pool).set(available)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    class TrueNASCollector:
        """Refreshes gauge values from the TrueNAS API on each scrape."""

        def collect(self):
            collect()
            return ()

    REGISTRY.register(TrueNASCollector())
    start_http_server(LISTEN_PORT)
    LOG.info("Serving /metrics on port %s", LISTEN_PORT)
    # start_http_server returns immediately; keep process alive so container doesn't exit
    signal.pause()


if __name__ == "__main__":
    main()
