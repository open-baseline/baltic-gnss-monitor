#!/usr/bin/env python3
"""
Daily historical ingestor for adsblol/globe_history_YYYY (ODbL 1.0).

Streams readsb trace archives directly without unpacking 3+ GB to disk.
Writes compact per-day summaries to data/daily/YYYY-MM-DD.json, plus
press-ready docs/data/daily_metrics.csv and docs/data/baseline.json.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import os
import re
import ssl
import statistics
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
DAILY_DIR = ROOT / "data" / "daily"
UNAVAILABLE_PATH = DAILY_DIR / "_unavailable.json"
CSV_PATH = ROOT / "docs" / "data" / "daily_metrics.csv"
BASELINE_PATH = ROOT / "docs" / "data" / "baseline.json"

USER_AGENT = "BalticGNSSMonitor/1.0 (open-data ODbL processor)"


def build_ssl_context() -> ssl.SSLContext:
    paths = ssl.get_default_verify_paths()
    if paths.cafile or paths.capath:
        return ssl.create_default_context()
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def in_bbox(lat: float, lon: float, bbox: dict) -> bool:
    return (
        bbox["lat_min"] <= lat < bbox["lat_max"]
        and bbox["lon_min"] <= lon <= bbox["lon_max"]
    )


def classify_gnss(nic, nac_p, nac_p_lt: int, nic_lt: int) -> str:
    if nic is None and nac_p is None:
        return "unknown"
    if (nic is not None and nic == 0) or (nac_p is not None and nac_p == 0):
        return "severe"
    if (nac_p is not None and nac_p < nac_p_lt) or (nic is not None and nic < nic_lt):
        return "degraded"
    return "clean"


def is_gnss_capable(source: str, nac_p, include_mlat_zero: bool) -> tuple[bool, bool]:
    s = (source or "").lower()
    if s.startswith("adsb"):
        return True, False
    if include_mlat_zero and s == "mlat" and nac_p == 0:
        return True, True
    return False, False


class DayAggregator:
    def __init__(self, date_str: str, cfg: dict):
        self.date_str = date_str
        self.cfg = cfg
        self.zones = cfg["zones"]
        rules = cfg["rules"]
        self.alt_min = rules["altitude_min_ft"]
        self.nac_p_lt = rules["nac_p_lt"]
        self.nic_lt = rules["nic_lt"]
        self.include_mlat_zero = rules["include_mlat_nac_p_zero"]

        self.outer_bbox = {
            "lat_min": min(z["bbox"]["lat_min"] for z in self.zones),
            "lat_max": max(z["bbox"]["lat_max"] for z in self.zones),
            "lon_min": min(z["bbox"]["lon_min"] for z in self.zones),
            "lon_max": max(z["bbox"]["lon_max"] for z in self.zones),
        }

        self.traces_seen = 0
        self.traces_in_outer = 0
        self.zone_planes: dict[str, dict[str, dict]] = {z["id"]: {} for z in self.zones}
        self.hourly: dict[str, list[dict[str, set[str]]]] = {
            z["id"]: [{"total": set(), "degraded": set()} for _ in range(24)]
            for z in self.zones
        }

    def process_trace(self, obj: dict) -> None:
        self.traces_seen += 1
        trace = obj.get("trace")
        if not trace:
            return

        ob = self.outer_bbox
        hit_outer = False
        for row in trace:
            if len(row) < 4:
                continue
            lat, lon = row[1], row[2]
            if lat is not None and lon is not None:
                if ob["lat_min"] <= lat < ob["lat_max"] and ob["lon_min"] <= lon <= ob["lon_max"]:
                    hit_outer = True
                    break
        if not hit_outer:
            return

        self.traces_in_outer += 1
        hx = str(obj.get("icao", "")).strip().lower()
        if not hx:
            return
        base_ts = float(obj.get("timestamp") or 0.0)
        aircraft_type = obj.get("t") or ""

        leg_ever_clean = False
        last_ac_meta: dict = {}
        flight = ""

        for row in trace:
            if len(row) < 4:
                continue
            t_off = row[0] or 0
            lat, lon, alt = row[1], row[2], row[3]
            flags = row[6] if len(row) > 6 and isinstance(row[6], int) else 0

            if flags & 2:
                leg_ever_clean = False
                last_ac_meta = {}

            ac_obj = row[8] if len(row) > 8 and isinstance(row[8], dict) else None
            if ac_obj:
                last_ac_meta = {**last_ac_meta, **ac_obj}
                if ac_obj.get("flight"):
                    flight = str(ac_obj["flight"]).strip()

            source = (
                row[9]
                if len(row) > 9 and isinstance(row[9], str)
                else last_ac_meta.get("type", "")
            )
            nic = last_ac_meta.get("nic")
            nac_p = last_ac_meta.get("nac_p")

            ok, is_mlat_fb = is_gnss_capable(source, nac_p, self.include_mlat_zero)
            if not ok:
                continue

            status = classify_gnss(nic, nac_p, self.nac_p_lt, self.nic_lt)
            if status == "clean":
                leg_ever_clean = True

            if lat is None or lon is None or not isinstance(alt, (int, float)) or alt < self.alt_min:
                continue
            if status == "unknown":
                continue

            matched_zone = None
            for z in self.zones:
                if in_bbox(lat, lon, z["bbox"]):
                    matched_zone = z["id"]
                    break
            if matched_zone is None:
                continue

            rec = self.zone_planes[matched_zone].get(hx)
            if rec is None:
                rec = {
                    "hex": hx,
                    "flight": flight,
                    "type": aircraft_type,
                    "statuses": set(),
                    "mlat_fallback": False,
                    "drop_in_zone": False,
                    "min_nic": nic,
                    "min_nac_p": nac_p,
                    "alt_ft": int(alt),
                    "lat": round(lat, 3),
                    "lon": round(lon, 3),
                }
                self.zone_planes[matched_zone][hx] = rec

            if flight and not rec["flight"]:
                rec["flight"] = flight
            rec["statuses"].add(status)
            if is_mlat_fb:
                rec["mlat_fallback"] = True
            if status in ("severe", "degraded") and leg_ever_clean:
                rec["drop_in_zone"] = True
            if nic is not None:
                rec["min_nic"] = nic if rec["min_nic"] is None else min(rec["min_nic"], nic)
            if nac_p is not None:
                rec["min_nac_p"] = nac_p if rec["min_nac_p"] is None else min(rec["min_nac_p"], nac_p)

            if base_ts > 0:
                hour = dt.datetime.fromtimestamp(base_ts + t_off, tz=dt.timezone.utc).hour
                self.hourly[matched_zone][hour]["total"].add(hx)
                if status in ("severe", "degraded"):
                    self.hourly[matched_zone][hour]["degraded"].add(hx)

    def to_summary(self, source_tag: str) -> dict:
        zone_out = []
        for z in self.zones:
            zid = z["id"]
            planes = list(self.zone_planes[zid].values())
            n = len(planes)
            degraded = [p for p in planes if "severe" in p["statuses"] or "degraded" in p["statuses"]]
            severe = [p for p in planes if "severe" in p["statuses"]]
            mlat_fb = [p for p in planes if p["mlat_fallback"]]
            drop_in = [p for p in planes if p["drop_in_zone"]]

            hourly_rows = []
            for h in range(24):
                ht = len(self.hourly[zid][h]["total"])
                hd = len(self.hourly[zid][h]["degraded"])
                hourly_rows.append({
                    "hour_utc": h,
                    "unique": ht,
                    "degraded": hd,
                    "degraded_pct": round((hd / ht) * 100, 1) if ht else 0.0,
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
                    "drop_in_zone": p["drop_in_zone"],
                    "lat": p["lat"],
                    "lon": p["lon"],
                }
                for p in sorted(
                    degraded,
                    key=lambda x: (
                        0 if x["drop_in_zone"] else 1,
                        0 if x["mlat_fallback"] else 1,
                        x["min_nic"] if x["min_nic"] is not None else 99,
                    ),
                )[:10]
            ]

            zone_out.append({
                "id": zid,
                "name": z["name"],
                "subtitle": z["subtitle"],
                "role": z["role"],
                "unique_aircraft": n,
                "degraded_aircraft": len(degraded),
                "severe_aircraft": len(severe),
                "mlat_fallback_aircraft": len(mlat_fb),
                "drop_in_zone_aircraft": len(drop_in),
                "degraded_pct": round((len(degraded) / n) * 100, 1) if n else 0.0,
                "severe_pct": round((len(severe) / n) * 100, 1) if n else 0.0,
                "hourly_utc": hourly_rows,
                "affected_samples": samples,
            })

        return {
            "date": self.date_str,
            "source_tag": source_tag,
            "license": "ODbL 1.0 (adsb.lol)",
            "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "traces_scanned": self.traces_seen,
            "traces_in_region": self.traces_in_outer,
            "zones": zone_out,
        }


def decode_trace_bytes(raw: bytes) -> dict:
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def ingest_from_tar_stream(stream, agg: DayAggregator) -> None:
    with tarfile.open(fileobj=stream, mode="r|*") as tf:
        for member in tf:
            if not member.isfile():
                continue
            name = member.name
            if "/traces/" not in name and not name.startswith("traces/"):
                continue
            if not (name.endswith(".json") or name.endswith(".json.gz")):
                continue
            f = tf.extractfile(member)
            if f is None:
                continue
            try:
                obj = decode_trace_bytes(f.read())
            except Exception:
                continue
            agg.process_trace(obj)


class MultiUrlStream:
    """Chains split tar assets (.tar.aa, .tar.ab, ...) into one sequential stream."""

    def __init__(self, urls: list[str]):
        self._urls = list(urls)
        self._ctx = build_ssl_context()
        self._current = None

    def _open_next(self) -> bool:
        if self._current is not None:
            self._current.close()
            self._current = None
        if not self._urls:
            return False
        url = self._urls.pop(0)
        print(f"Streaming asset: {url.rsplit('/', 1)[-1]}")
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        self._current = urllib.request.urlopen(req, timeout=60, context=self._ctx)
        return True

    def read(self, size: int = -1) -> bytes:
        if size == 0:
            return b""
        buf = bytearray()
        target = size if size > 0 else 65536
        while len(buf) < target:
            if self._current is None and not self._open_next():
                break
            chunk = self._current.read(target - len(buf))
            if chunk:
                buf.extend(chunk)
            else:
                if not self._open_next():
                    break
        return bytes(buf)

    def close(self) -> None:
        if self._current is not None:
            self._current.close()
            self._current = None


def fetch_github_json(url: str) -> dict | list:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30, context=build_ssl_context()) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_unavailable_dates() -> set[str]:
    if not UNAVAILABLE_PATH.exists():
        return set()
    try:
        return set(json.loads(UNAVAILABLE_PATH.read_text(encoding="utf-8")))
    except Exception:
        return set()


def save_unavailable_dates(dates: set[str]) -> None:
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    UNAVAILABLE_PATH.write_text(json.dumps(sorted(dates), indent=2), encoding="utf-8")


def resolve_release_for_date(date_str: str) -> tuple[str, list[str]] | None:
    """
    Looks up adsblol/globe_history_YYYY directly by tag for a specific date.
    Tries prod-0 first, then staging-0 as fallback. Returns None on HTTP 404.
    """
    year = date_str[:4]
    dotted = date_str.replace("-", ".")
    for suffix in ("planes-readsb-prod-0", "planes-readsb-staging-0"):
        tag = f"v{dotted}-{suffix}"
        url = f"https://api.github.com/repos/adsblol/globe_history_{year}/releases/tags/{tag}"
        try:
            rel = fetch_github_json(url)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                continue
            raise
        assets = sorted(
            a["browser_download_url"]
            for a in rel.get("assets", [])
            if ".tar" in a.get("name", "")
        )
        if assets:
            return tag, assets
    return None


def iter_dates_backwards(start_date: dt.date, end_date: dt.date) -> list[str]:
    days = []
    cur = end_date
    while cur >= start_date:
        days.append(cur.isoformat())
        cur -= dt.timedelta(days=1)
    return days


def run_date_batch(candidate_dates: list[str], max_count: int, cfg: dict) -> int:
    today_utc = dt.datetime.now(dt.timezone.utc).date()
    unavailable = load_unavailable_dates()
    processed = 0

    for date_str in candidate_dates:
        if processed >= max_count:
            break
        if (DAILY_DIR / f"{date_str}.json").exists():
            continue
        if date_str in unavailable:
            continue

        try:
            resolved = resolve_release_for_date(date_str)
        except Exception as exc:
            print(f"Lookup error for {date_str}: {exc} (skipping)")
            continue

        if resolved is None:
            d_obj = dt.date.fromisoformat(date_str)
            # Only cache 404 permanently once date is >= 3 days old
            if (today_utc - d_obj).days >= 3:
                unavailable.add(date_str)
                save_unavailable_dates(unavailable)
                print(f"No adsb.lol archive for {date_str} (marked unavailable)")
            else:
                print(f"Archive for {date_str} not published yet")
            continue

        tag, assets = resolved
        try:
            process_one_release(date_str, tag, assets, cfg)
            rebuild_exports(cfg)
            processed += 1
        except Exception as exc:
            print(f"Failed processing {date_str} ({tag}): {exc} (continuing)")
            continue

    return processed


def rebuild_exports(cfg: dict) -> dict | None:
    daily_files = sorted(DAILY_DIR.glob("????-??-??.json"))
    if not daily_files:
        return None

    rows = []
    series_by_zone: dict[str, list[dict]] = {}

    for p in daily_files:
        d = json.loads(p.read_text(encoding="utf-8"))
        for z in d["zones"]:
            row = {
                "date": d["date"],
                "zone_id": z["id"],
                "zone_name": z["name"],
                "role": z["role"],
                "unique_aircraft": z["unique_aircraft"],
                "degraded_aircraft": z["degraded_aircraft"],
                "severe_aircraft": z["severe_aircraft"],
                "mlat_fallback_aircraft": z["mlat_fallback_aircraft"],
                "drop_in_zone_aircraft": z["drop_in_zone_aircraft"],
                "degraded_pct": z["degraded_pct"],
                "severe_pct": z["severe_pct"],
            }
            rows.append(row)
            series_by_zone.setdefault(z["id"], []).append(row)

    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    p_level = cfg["rules"]["anomaly_percentile"] / 100.0
    ctrl_max = cfg["rules"]["control_max_pct_for_alert"]

    control_latest = 0.0
    for z in cfg["zones"]:
        if z["role"] == "control" and z["id"] in series_by_zone:
            control_latest = series_by_zone[z["id"]][-1]["degraded_pct"]

    baseline = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "days_count": len(daily_files),
        "date_range": [daily_files[0].stem, daily_files[-1].stem],
        "control_latest_pct": control_latest,
        "anomaly_triggered": False,
        "anomaly_zones": [],
        "zones": {},
        "series": series_by_zone,
    }

    for z in cfg["zones"]:
        zid = z["id"]
        zrows = series_by_zone.get(zid, [])
        if not zrows:
            continue
        pcts = [r["degraded_pct"] for r in zrows]
        window90 = pcts[-90:]
        sorted_w = sorted(window90)
        p_idx = min(len(sorted_w) - 1, int(round(p_level * (len(sorted_w) - 1))))
        p95 = sorted_w[p_idx]
        med = round(statistics.median(window90), 1)
        last7 = round(sum(pcts[-7:]) / len(pcts[-7:]), 1)
        latest = zrows[-1]["degraded_pct"]

        is_anom = (
            z["role"] == "target"
            and len(window90) >= 14
            and latest > p95
            and control_latest <= ctrl_max
        )
        if is_anom:
            baseline["anomaly_triggered"] = True
            baseline["anomaly_zones"].append(zid)

        baseline["zones"][zid] = {
            "name": z["name"],
            "subtitle": z["subtitle"],
            "role": z["role"],
            "days": len(zrows),
            "median_90d_pct": med,
            "p95_90d_pct": p95,
            "last_7d_avg_pct": last7,
            "latest_date": zrows[-1]["date"],
            "latest_degraded_pct": latest,
            "latest_severe_pct": zrows[-1]["severe_pct"],
            "latest_unique_aircraft": zrows[-1]["unique_aircraft"],
            "latest_degraded_aircraft": zrows[-1]["degraded_aircraft"],
            "latest_mlat_fallback": zrows[-1]["mlat_fallback_aircraft"],
            "latest_drop_in_zone": zrows[-1]["drop_in_zone_aircraft"],
            "anomaly": is_anom,
        }

    BASELINE_PATH.write_text(json.dumps(baseline, indent=2), encoding="utf-8")
    print(f"Updated {CSV_PATH.relative_to(ROOT)} ({len(rows)} rows) and {BASELINE_PATH.relative_to(ROOT)}")
    return baseline


def process_one_release(date_str: str, tag: str, assets: list[str], cfg: dict) -> None:
    agg = DayAggregator(date_str, cfg)
    stream = MultiUrlStream(assets)
    try:
        ingest_from_tar_stream(stream, agg)
    finally:
        stream.close()
    summary = agg.to_summary(tag)
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    (DAILY_DIR / f"{date_str}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved data/daily/{date_str}.json (scanned {summary['traces_scanned']} traces, {summary['traces_in_region']} in region)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest daily adsb.lol globe_history release")
    parser.add_argument("--date", help="Date YYYY-MM-DD (auto-detected with --latest / --backfill-days)")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--latest", action="store_true", help="Ingest latest prod release if not yet processed")
    src.add_argument("--backfill-days", type=int, help="Backfill missing days within the latest N available days")
    src.add_argument("--tag", help="Specific GitHub release tag in adsblol/globe_history_YYYY")
    src.add_argument("--stdin-tar", action="store_true", help="Read tar stream from stdin")
    src.add_argument("--rebuild-exports-only", action="store_true", help="Only rebuild CSV and baseline.json")
    parser.add_argument("--max-per-run", type=int, default=10, help="Max days to process in one --backfill-days run")
    parser.add_argument("--year", type=int, default=dt.datetime.now(dt.timezone.utc).year)
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    if args.rebuild_exports_only:
        rebuild_exports(cfg)
        return 0

    hist_cfg = cfg.get("history", {})
    floor_date = dt.date.fromisoformat(hist_cfg.get("start_date", "2025-01-01"))
    yesterday = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)

    if args.backfill_days:
        window_start = max(floor_date, yesterday - dt.timedelta(days=args.backfill_days - 1))
        candidates = iter_dates_backwards(window_start, yesterday)
        n_done = run_date_batch(candidates, args.max_per_run, cfg)
        print(f"Backfill batch complete: processed {n_done} day(s) (range {window_start} -> {yesterday})")
        if n_done == 0:
            rebuild_exports(cfg)
        return 0

    if args.latest:
        # 1) Always fetch most recent days first (yesterday & day before)
        # 2) Then automatically backfill missing older days down to history.start_date (2025-01-01)
        auto_n = int(hist_cfg.get("auto_backfill_per_run", 12))
        candidates = iter_dates_backwards(floor_date, yesterday)
        n_done = run_date_batch(candidates, max(1, auto_n), cfg)
        print(f"Daily + auto-backfill complete: processed {n_done} day(s) toward {floor_date}")
        if n_done == 0:
            rebuild_exports(cfg)
        return 0

    if not args.date:
        raise ValueError("--date is required unless --latest or --backfill-days is used")

    if args.stdin_tar:
        agg = DayAggregator(args.date, cfg)
        ingest_from_tar_stream(sys.stdin.buffer, agg)
        summary = agg.to_summary("stdin-tar")
        DAILY_DIR.mkdir(parents=True, exist_ok=True)
        (DAILY_DIR / f"{args.date}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"Saved data/daily/{args.date}.json (scanned {summary['traces_scanned']} traces)")
    else:
        rel = fetch_github_json(
            f"https://api.github.com/repos/adsblol/globe_history_{args.year}/releases/tags/{args.tag}"
        )
        assets = sorted(
            a["browser_download_url"] for a in rel.get("assets", []) if ".tar" in a.get("name", "")
        )
        if not assets:
            raise RuntimeError(f"No tar assets found for {args.tag}")
        process_one_release(args.date, args.tag, assets, cfg)

    rebuild_exports(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
