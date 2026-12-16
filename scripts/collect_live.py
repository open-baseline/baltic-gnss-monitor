#!/usr/bin/env python3
"""
Live ADS-B snapshot collector and analyzer across configured Baltic zones.
Outputs clean aggregated JSON to docs/data/latest_snapshot.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
RAW_DIR = ROOT / "data" / "raw"
OUT_SNAPSHOT = ROOT / "docs" / "data" / "latest_snapshot.json"

API_BASES = [
    ("adsb.lol", "https://api.adsb.lol/v2/point/{lat}/{lon}/{radius}"),
    ("airplanes.live", "https://api.airplanes.live/v2/point/{lat}/{lon}/{radius}"),
    ("adsb.one", "https://api.adsb.one/v2/point/{lat}/{lon}/{radius}"),
]

USER_AGENT = "BalticGNSSMonitor/1.0 (open-data ODbL collector)"


def build_ssl_context() -> ssl.SSLContext:
    paths = ssl.get_default_verify_paths()
    if paths.cafile or paths.capath:
        return ssl.create_default_context()
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


SSL_CONTEXT = build_ssl_context()


def fetch_json(url: str, timeout: int = 20) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_zone_point(lat: float, lon: float, radius_nm: int) -> tuple[str, dict]:
    errors = []
    for name, template in API_BASES:
        url = template.format(lat=lat, lon=lon, radius=radius_nm)
        try:
            payload = fetch_json(url)
            if isinstance(payload, dict) and "ac" in payload:
                return name, payload
            errors.append(f"{name}: missing 'ac' array")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            errors.append(f"{name}: {exc}")
    raise RuntimeError("All ADS-B endpoints failed: " + "; ".join(errors))


def in_bbox(lat: float, lon: float, bbox: dict) -> bool:
    return (
        bbox["lat_min"] <= lat < bbox["lat_max"]
        and bbox["lon_min"] <= lon <= bbox["lon_max"]
    )


def is_gnss_capable(ac: dict, include_mlat_zero: bool) -> tuple[bool, bool]:
    t = str(ac.get("type", "")).lower()
    if t.startswith("adsb"):
        return True, False
    if include_mlat_zero and t == "mlat" and ac.get("nac_p") == 0:
        return True, True
    return False, False


def classify_gnss(ac: dict, nac_p_lt: int, nic_lt: int) -> str:
    nic = ac.get("nic")
    nac_p = ac.get("nac_p")
    if nic is None and nac_p is None:
        return "unknown"
    if (nic is not None and nic == 0) or (nac_p is not None and nac_p == 0):
        return "severe"
    if (nac_p is not None and nac_p < nac_p_lt) or (nic is not None and nic < nic_lt):
        return "degraded"
    return "clean"


def collect_rounds(cfg: dict, rounds: int, interval: int) -> list[dict]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    snapshots = []
    for r in range(1, rounds + 1):
        ts = dt.datetime.now(dt.timezone.utc)
        stamp = ts.strftime("%Y%m%dT%H%M%SZ")
        snap = {"fetched_at_utc": ts.isoformat(), "round": r, "zones": {}}
        for idx, z in enumerate(cfg["zones"]):
            if idx > 0:
                time.sleep(1.5)
            q = z["query"]
            source, payload = fetch_zone_point(q["lat"], q["lon"], q["radius_nm"])
            snap["zones"][z["id"]] = {
                "source": source,
                "now": payload.get("now"),
                "ac": payload.get("ac", []),
            }
        (RAW_DIR / f"snapshot_{stamp}.json").write_text(json.dumps(snap), encoding="utf-8")
        snapshots.append(snap)
        if r < rounds:
            time.sleep(interval)
    return snapshots


def analyze_snapshots(cfg: dict, raw_snapshots: list[dict]) -> dict:
    rules = cfg["rules"]
    alt_min = rules["altitude_min_ft"]
    nac_p_lt = rules["nac_p_lt"]
    nic_lt = rules["nic_lt"]
    inc_mlat = rules["include_mlat_nac_p_zero"]

    timestamps = []
    sources_used = set()
    hex_ever_clean: set[str] = set()
    zone_planes: dict[str, dict[str, dict]] = {z["id"]: {} for z in cfg["zones"]}
    zone_diag: dict[str, dict[str, int]] = {
        z["id"]: {
            "raw_in_radius": 0,
            "in_bbox": 0,
            "excluded_non_adsb": 0,
            "excluded_low_alt": 0,
            "excluded_no_gnss": 0,
            "valid_observations": 0,
        }
        for z in cfg["zones"]
    }

    for snap in raw_snapshots:
        timestamps.append(snap["fetched_at_utc"])
        for z in cfg["zones"]:
            zid = z["id"]
            zdata = snap["zones"].get(zid, {})
            if zdata.get("source"):
                sources_used.add(zdata["source"])
            for ac in zdata.get("ac", []):
                ok, _ = is_gnss_capable(ac, inc_mlat)
                if ok and classify_gnss(ac, nac_p_lt, nic_lt) == "clean":
                    hx = str(ac.get("hex", "")).strip().lower()
                    if hx:
                        hex_ever_clean.add(hx)

    for snap in raw_snapshots:
        for z in cfg["zones"]:
            zid = z["id"]
            bbox = z["bbox"]
            ac_list = snap["zones"].get(zid, {}).get("ac", [])
            zone_diag[zid]["raw_in_radius"] += len(ac_list)

            for ac in ac_list:
                lat, lon = ac.get("lat"), ac.get("lon")
                if lat is None or lon is None or not in_bbox(lat, lon, bbox):
                    continue
                zone_diag[zid]["in_bbox"] += 1

                ok, is_mlat_fb = is_gnss_capable(ac, inc_mlat)
                if not ok:
                    zone_diag[zid]["excluded_non_adsb"] += 1
                    continue

                alt = ac.get("alt_baro")
                if not isinstance(alt, (int, float)) or alt < alt_min:
                    zone_diag[zid]["excluded_low_alt"] += 1
                    continue

                status = classify_gnss(ac, nac_p_lt, nic_lt)
                if status == "unknown":
                    zone_diag[zid]["excluded_no_gnss"] += 1
                    continue

                zone_diag[zid]["valid_observations"] += 1
                hx = str(ac.get("hex", "")).strip().lower()
                if not hx:
                    continue

                rec = zone_planes[zid].get(hx)
                if rec is None:
                    rec = {
                        "hex": hx,
                        "flight": (ac.get("flight") or "").strip(),
                        "type": ac.get("t") or "",
                        "statuses": set(),
                        "mlat_fallback": False,
                        "min_nic": ac.get("nic"),
                        "min_nac_p": ac.get("nac_p"),
                        "lat": lat,
                        "lon": lon,
                        "alt_ft": int(alt),
                    }
                    zone_planes[zid][hx] = rec

                rec["statuses"].add(status)
                if is_mlat_fb:
                    rec["mlat_fallback"] = True
                if ac.get("nic") is not None:
                    rec["min_nic"] = ac["nic"] if rec["min_nic"] is None else min(rec["min_nic"], ac["nic"])
                if ac.get("nac_p") is not None:
                    rec["min_nac_p"] = ac["nac_p"] if rec["min_nac_p"] is None else min(rec["min_nac_p"], ac["nac_p"])
                rec["lat"] = lat
                rec["lon"] = lon
                rec["alt_ft"] = int(alt)

    zone_results = []
    map_points = []

    for z in cfg["zones"]:
        zid = z["id"]
        planes = list(zone_planes[zid].values())
        n = len(planes)
        degraded = [p for p in planes if "severe" in p["statuses"] or "degraded" in p["statuses"]]
        severe = [p for p in planes if "severe" in p["statuses"]]
        mlat_fb = [p for p in planes if p["mlat_fallback"]]
        drop_in = [p for p in degraded if ("clean" in p["statuses"] or p["hex"] in hex_ever_clean)]

        for p in planes:
            worst = (
                "severe" if "severe" in p["statuses"]
                else ("degraded" if "degraded" in p["statuses"] else "clean")
            )
            map_points.append({
                "zone_id": zid,
                "hex": p["hex"],
                "flight": p["flight"],
                "aircraft_type": p["type"],
                "lat": round(p["lat"], 4),
                "lon": round(p["lon"], 4),
                "alt_ft": p["alt_ft"],
                "min_nic": p["min_nic"],
                "min_nac_p": p["min_nac_p"],
                "mlat_fallback": p["mlat_fallback"],
                "status": worst,
            })

        samples = [
            {
                "hex": p["hex"],
                "flight": p["flight"] or "—",
                "type": p["type"] or "—",
                "alt_ft": p["alt_ft"],
                "min_nic": p["min_nic"],
                "min_nac_p": p["min_nac_p"],
                "mlat_fallback": p["mlat_fallback"],
                "severity": "severe" if "severe" in p["statuses"] else "degraded",
                "lat": round(p["lat"], 3),
                "lon": round(p["lon"], 3),
            }
            for p in sorted(
                degraded,
                key=lambda x: (
                    0 if x["mlat_fallback"] else (1 if "severe" in x["statuses"] else 2),
                    x["min_nic"] if x["min_nic"] is not None else 99,
                ),
            )[:10]
        ]

        zone_results.append({
            "id": zid,
            "name": z["name"],
            "subtitle": z["subtitle"],
            "role": z["role"],
            "bbox": z["bbox"],
            "unique_aircraft": n,
            "degraded_aircraft": len(degraded),
            "severe_aircraft": len(severe),
            "mlat_fallback_aircraft": len(mlat_fb),
            "drop_in_zone_aircraft": len(drop_in),
            "degraded_pct": round((len(degraded) / n) * 100, 1) if n else 0.0,
            "severe_pct": round((len(severe) / n) * 100, 1) if n else 0.0,
            "diagnostics": zone_diag[zid],
            "affected_samples": samples,
        })

    return {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "live_snapshot",
        "snapshot_count": len(raw_snapshots),
        "window_utc": {"start": min(timestamps), "end": max(timestamps)},
        "sources": sorted(sources_used),
        "zones": zone_results,
        "map_points": map_points,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect or re-analyze live ADS-B snapshots")
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--interval", type=int, default=15)
    parser.add_argument("--analyze-only", action="store_true", help="Re-analyze existing files in data/raw/")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if args.analyze_only:
        files = sorted(RAW_DIR.glob("snapshot_*.json"))
        if not files:
            raise FileNotFoundError(f"No snapshots found in {RAW_DIR}")
        raw_snapshots = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    else:
        raw_snapshots = collect_rounds(cfg, args.rounds, args.interval)

    summary = analyze_snapshots(cfg, raw_snapshots)
    OUT_SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    OUT_SNAPSHOT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_SNAPSHOT.relative_to(ROOT)} ({summary['snapshot_count']} snapshots)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
