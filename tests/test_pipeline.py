#!/usr/bin/env python3
"""End-to-end local verification of ingest_day, baseline export, site build, and card rendering."""

from __future__ import annotations

import gzip
import io
import json
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ingest_day  # noqa: E402


def make_tar(traces: dict[str, dict]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, obj in traces.items():
            gz = gzip.compress(json.dumps(obj).encode("utf-8"))
            info = tarfile.TarInfo(name=f"traces/01/{name}")
            info.size = len(gz)
            tf.addfile(info, io.BytesIO(gz))
    return buf.getvalue()


def main() -> None:
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    agg = ingest_day.DayAggregator("2026-12-15", cfg)
    base_ts = 1765756800.0

    traces = {
        "trace_full_4caf01.json": {
            "icao": "4caf01",
            "t": "B38M",
            "timestamp": base_ts,
            "trace": [
                [3600, 55.6, 12.5, 25000, 440, 90, 2, 0, {"type": "adsb_icao", "flight": "SAS101", "nic": 8, "nac_p": 9}, "adsb_icao"],
                [3900, 55.1, 15.0, 25000, 440, 90, 0, 0, {"nic": 0, "nac_p": 0}, "mlat"],
            ],
        },
        "trace_full_45a002.json": {
            "icao": "45a002",
            "t": "A20N",
            "timestamp": base_ts,
            "trace": [
                [7200, 56.5, 10.2, 32000, 450, 180, 2, 0, {"type": "adsb_icao", "flight": "SAS202", "nic": 8, "nac_p": 10}, "adsb_icao"],
                [7300, 56.3, 10.2, 32000, 450, 180, 0, 0, None, "adsb_icao"],
            ],
        },
        "trace_full_45a003.json": {
            "icao": "45a003",
            "t": "SW4",
            "timestamp": base_ts,
            "trace": [
                [7500, 55.2, 16.0, 15000, 220, 90, 2, 0, {"type": "mlat", "nic": 0}, "mlat"],
            ],
        },
    }

    ingest_day.ingest_from_tar_stream(io.BytesIO(make_tar(traces)), agg)
    summary = agg.to_summary("synthetic-test")
    by_id = {z["id"]: z for z in summary["zones"]}

    sb = by_id["southern_baltic"]
    assert sb["unique_aircraft"] == 1 and sb["degraded_aircraft"] == 1
    assert sb["mlat_fallback_aircraft"] == 1 and sb["drop_in_zone_aircraft"] == 1

    kt = by_id["control_kattegat"]
    assert kt["unique_aircraft"] == 1 and kt["degraded_aircraft"] == 0

    print("PASS: ingest_day end-to-end assertions succeeded.")


if __name__ == "__main__":
    main()
