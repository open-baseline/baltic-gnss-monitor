#!/usr/bin/env python3
"""
Renders the Forensic Plate 1200x675 PNG chart card (docs/latest_card.png)
and social post draft (docs/latest_post.txt).

Shows ONE unified, unmistakable chart: total daily Baltic GNSS interference
events over time (sharp red bars + bone 7-day rolling mean) benchmarked
against the western Kattegat control zone at the base. Zero rounded corners.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", tempfile.gettempdir())

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
DOCS_DIR = ROOT / "docs"
SNAPSHOT_PATH = DOCS_DIR / "data" / "latest_snapshot.json"
BASELINE_PATH = DOCS_DIR / "data" / "baseline.json"
OUT_PNG = DOCS_DIR / "latest_card.png"
OUT_TXT = DOCS_DIR / "latest_post.txt"

BG = "#0B0C0D"
PANEL = "#101214"
GRID = "#1E2125"
RULE = "#3A3F46"
BONE = "#ECEAE4"
ASH = "#8A9098"
RED = "#EB331E"
OCHRE = "#E0A12B"


def aggregate_daily(cfg: dict, baseline: dict) -> list[dict]:
    target_ids = [z["id"] for z in cfg["zones"] if z["role"] == "target"]
    ctrl_id = next((z["id"] for z in cfg["zones"] if z["role"] == "control"), "control_kattegat")
    dates = sorted({r["date"] for rows in baseline["series"].values() for r in rows})
    out = []
    for date in dates:
        b_ev = b_tot = b_sev = b_drop = 0
        for zid in target_ids:
            r = next((x for x in baseline["series"].get(zid, []) if x["date"] == date), None)
            if r:
                b_ev += r["degraded_aircraft"]
                b_tot += r["unique_aircraft"]
                b_sev += r["severe_aircraft"]
                b_drop += r["drop_in_zone_aircraft"]
        cr = next((x for x in baseline["series"].get(ctrl_id, []) if x["date"] == date), None)
        c_ev = cr["degraded_aircraft"] if cr else 0
        c_tot = cr["unique_aircraft"] if cr else 0
        out.append({
            "date": date,
            "b_events": b_ev,
            "b_total": b_tot,
            "b_severe": b_sev,
            "b_drop": b_drop,
            "b_pct": (b_ev / b_tot * 100.0) if b_tot else 0.0,
            "c_events": c_ev,
            "c_total": c_tot,
            "c_pct": (c_ev / c_tot * 100.0) if c_tot else 0.0,
        })
    for i in range(len(out)):
        win = out[max(0, i - 6) : i + 1]
        out[i]["b_events_7d"] = sum(d["b_events"] for d in win) / len(win)
    return out


def build_post_text(cfg: dict, baseline: dict | None, snapshot: dict | None) -> str:
    name = cfg["project"]["name"]
    site_url = cfg["project"].get("site_url", "").strip()

    if baseline and baseline.get("days_count", 0) >= 1:
        daily = aggregate_daily(cfg, baseline)
        last = daily[-1]
        total_ev = sum(d["b_events"] for d in daily)
        total_b = sum(d["b_total"] for d in daily)
        avg_ev = round(total_ev / len(daily))
        rate_b = (total_ev / total_b * 100.0) if total_b else 0.0
        header = f"{name} · {last['date']}"
        if baseline.get("anomaly_triggered"):
            header += " [>P95]"
        lines = [
            header,
            "",
            f"• Baltic Sea: {last['b_events']} affected flights ({last['b_pct']:.1f}%)",
            f"• {len(daily)}d total: {total_ev:,} events (~{avg_ev}/day, {rate_b:.1f}%)",
            f"• Kattegat control: {last['c_events']} ({last['c_pct']:.1f}%)",
            "",
            f"Open CSV & method (adsb.lol · ODbL 1.0): {site_url}" if site_url else "Open CSV & method (adsb.lol · ODbL 1.0)",
        ]
        return "\n".join(lines)

    if snapshot:
        ts = snapshot["window_utc"]["end"].replace("T", " ")[:16] + "Z"
        lines = [f"{name} · {ts} (≥10k ft)", ""]
        for z in snapshot["zones"]:
            lines.append(
                f"• {z['name']}: {z['degraded_pct']:.1f}% ({z['degraded_aircraft']}/{z['unique_aircraft']})"
            )
        footer = f"Method & data (adsb.lol · ODbL 1.0): {site_url}" if site_url else "Method & data (adsb.lol · ODbL 1.0)"
        lines.extend(["", footer])
        return "\n".join(lines)

    return f"{name} · No data available."


def render_png(cfg: dict, baseline: dict | None, snapshot: dict | None) -> None:
    fig = plt.figure(figsize=(12, 6.75), dpi=200, facecolor=BG)
    bg = fig.add_axes([0, 0, 1, 1], facecolor=BG)
    bg.set_xlim(0, 1200)
    bg.set_ylim(0, 675)
    bg.axis("off")

    # Outer 1px forensic frame
    bg.add_patch(Rectangle((24, 24), 1152, 627, facecolor=BG, edgecolor=RULE, linewidth=1.0))
    # Top header band
    bg.add_patch(Rectangle((24, 594), 1152, 57, facecolor=PANEL, edgecolor=RULE, linewidth=1.0))
    bg.add_patch(Rectangle((24, 594), 10, 57, facecolor=RED, edgecolor="none"))

    bg.text(48, 616, cfg["project"]["name"].upper(),
            fontsize=17, fontweight="bold", color=BONE, family="sans-serif")
    bg.text(48, 601, "COMBINED BALTIC SEA GNSS INTERFERENCE EVENTS OVER TIME (CIVIL FLIGHTS ≥ 10,000 FT)",
            fontsize=8.2, color=ASH, family="monospace")

    use_series = baseline is not None and baseline.get("days_count", 0) >= 2

    if use_series:
        daily = aggregate_daily(cfg, baseline)
        n = len(daily)
        sum_b_ev = sum(d["b_events"] for d in daily)
        sum_b_tot = sum(d["b_total"] for d in daily)
        sum_c_ev = sum(d["c_events"] for d in daily)
        sum_c_tot = sum(d["c_total"] for d in daily)
        avg_day = round(sum_b_ev / n)
        b_rate = (sum_b_ev / sum_b_tot * 100.0) if sum_b_tot else 0.0
        c_rate = (sum_c_ev / sum_c_tot * 100.0) if sum_c_tot else 0.0

        bg.text(1158, 624, f"{daily[0]['date']} → {daily[-1]['date']}  ·  {n} DAYS",
                fontsize=9.5, fontweight="bold", color=BONE, family="monospace", ha="right")
        bg.text(1158, 605, f"ADSB.LOL (ODBL 1.0)  ·  {sum_b_tot + sum_c_tot:,} AIRCRAFT-DAYS",
                fontsize=8.3, color=ASH, family="monospace", ha="right")

        # KPI strip (3 crisp forensic cells)
        bg.add_patch(Rectangle((24, 514), 1152, 80, facecolor=PANEL, edgecolor=RULE, linewidth=1.0))
        bg.add_patch(Rectangle((444, 514), 1, 80, facecolor=GRID, edgecolor="none"))
        bg.add_patch(Rectangle((824, 514), 1, 80, facecolor=GRID, edgecolor="none"))

        bg.text(44, 548, f"{sum_b_ev:,}", fontsize=30, fontweight="bold", color=RED, family="monospace")
        bg.text(210, 566, "TOTAL BALTIC EVENTS", fontsize=9.5, fontweight="bold", color=BONE, family="monospace")
        bg.text(210, 548, f"~{avg_day:,} affected civil flights / day", fontsize=9.5, color=ASH, family="sans-serif")
        bg.text(210, 531, f"{b_rate:.1f}% of {sum_b_tot:,} Baltic flights", fontsize=9, color=ASH, family="monospace")

        bg.text(464, 548, f"{sum_c_ev:,}", fontsize=30, fontweight="bold", color=BONE, family="monospace")
        bg.text(570, 566, "KATTEGAT CONTROL", fontsize=9.5, fontweight="bold", color=BONE, family="monospace")
        bg.text(570, 548, f"{c_rate:.1f}% of {sum_c_tot:,} flights", fontsize=9.5, color=ASH, family="sans-serif")
        bg.text(570, 531, "Western reference (normal sky)", fontsize=9, color=ASH, family="monospace")

        last = daily[-1]
        bg.text(844, 548, f"{last['b_events']:,}", fontsize=30, fontweight="bold", color=RED, family="monospace")
        bg.text(952, 566, f"LATEST · {last['date']}", fontsize=9.5, fontweight="bold", color=BONE, family="monospace")
        bg.text(952, 548, f"{last['b_pct']:.1f}% Baltic vs {last['c_pct']:.1f}% Ctrl", fontsize=9.5, color=ASH, family="sans-serif")
        bg.text(952, 531, f"{last['b_drop']} confirmed drop-in-zone", fontsize=9, color=ASH, family="monospace")

        # Main unified events-over-time chart
        ax = fig.add_axes([0.075, 0.215, 0.885, 0.505], facecolor=BG)
        max_ev = max(100, max(d["b_events"] for d in daily))
        y_top = int(math.ceil(max_ev / 100.0) * 100)
        step = 100 if y_top <= 400 else (200 if y_top <= 1000 else int(math.ceil(y_top / 5 / 100) * 100))

        ax.set_xlim(-0.6, n - 0.4)
        ax.set_ylim(0, y_top)

        for yv in range(0, y_top + 1, step):
            ax.axhline(yv, color=RULE if yv == 0 else GRID, linewidth=1.1 if yv == 0 else 0.9, zorder=1)

        xs = list(range(n))
        b_evs = [d["b_events"] for d in daily]
        b_7d = [d["b_events_7d"] for d in daily]
        c_evs = [d["c_events"] for d in daily]

        bar_w = 0.72 if n <= 45 else (0.82 if n <= 120 else 0.9)
        ax.bar(xs, b_evs, width=bar_w, color=RED, alpha=0.88, edgecolor="none", zorder=2, label="Baltic events / day")
        ax.bar(xs, c_evs, width=bar_w, color=BONE, alpha=0.95, edgecolor="none", zorder=3, label="Kattegat control")
        ax.plot(xs, b_7d, color=BONE, linewidth=2.2, zorder=4, label="7-day rolling mean")

        # Annotate peak day cleanly
        peak_i = max(range(n), key=lambda i: b_evs[i])
        peak_v = b_evs[peak_i]
        ha_peak = "right" if peak_i > n * 0.75 else ("left" if peak_i < n * 0.25 else "center")
        ax.text(peak_i, min(y_top - step * 0.12, peak_v + y_top * 0.03),
                f"PEAK {peak_v} ({daily[peak_i]['date'][5:]})",
                fontsize=8.5, fontweight="bold", color=BONE, family="monospace", ha=ha_peak, zorder=5)

        ax.set_yticks(list(range(0, y_top + 1, step)))
        ax.set_yticklabels([f"{v:,}" for v in range(0, y_top + 1, step)], fontsize=9, family="monospace", color=ASH)
        ax.set_ylabel("AFFECTED AIRCRAFT / DAY", fontsize=8.5, color=ASH, family="monospace", labelpad=8)

        max_ticks = 7
        stride = max(1, math.ceil((n - 1) / (max_ticks - 1)))
        tick_idxs = sorted({0, n - 1, *range(0, n, stride)})
        ax.set_xticks(tick_idxs)
        ax.set_xticklabels([daily[i]["date"][:7] if n > 120 else daily[i]["date"][5:] for i in tick_idxs],
                           fontsize=9, family="monospace", color=ASH)
        ax.tick_params(axis="both", length=4, color=RULE, width=1.0)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(RULE)
            ax.spines[sp].set_linewidth(1.0)

        # Inline top legend strip (clean monochrome + red)
        bg.add_patch(Rectangle((90, 495), 11, 11, facecolor=RED, edgecolor="none"))
        bg.text(108, 496.5, "BALTIC SEA EVENTS / DAY (3 CORRIDORS)", fontsize=8.5, color=BONE, family="monospace")
        bg.plot([420, 444], [500.5, 500.5], color=BONE, linewidth=2.2)
        bg.text(452, 496.5, "7-DAY ROLLING AVERAGE", fontsize=8.5, color=BONE, family="monospace")
        bg.add_patch(Rectangle((660, 495), 11, 11, facecolor=BONE, edgecolor="none"))
        bg.text(678, 496.5, "KATTEGAT CONTROL ZONE (BASE)", fontsize=8.5, color=ASH, family="monospace")

        # Short plain explanation footer inside plate
        bg.add_patch(Rectangle((24, 56), 1152, 56, facecolor=PANEL, edgecolor=RULE, linewidth=1.0))
        bg.text(44, 92, "PLAIN READOUT", fontsize=8.5, fontweight="bold", color=RED, family="monospace")
        bg.text(165, 92,
                f"Every red bar counts unique civil airliners (≥10,000 ft) losing GPS integrity across the Baltic Sea ({b_rate:.1f}% overall).",
                fontsize=9.3, color=BONE, family="sans-serif")
        bg.text(165, 72,
                f"Kattegat control averages {c_rate:.1f}% ({sum_c_ev:,} events) — confirming persistent regional RF interference, not feed noise.",
                fontsize=9.2, color=ASH, family="sans-serif")
    else:
        # Fallback if only live snapshot exists
        ts = snapshot["window_utc"]["end"].replace("T", " ")[:16] + " UTC" if snapshot else "NO DATA"
        bg.text(1158, 616, f"LIVE SNAPSHOT · {ts}", fontsize=9.5, color=BONE, family="monospace", ha="right")
        zones = snapshot["zones"] if snapshot else []
        y_top = 480
        for idx, z in enumerate(zones):
            y = y_top - idx * 96
            is_ctrl = z["role"] == "control"
            if is_ctrl:
                bg.add_patch(Rectangle((48, y - 20), 1104, 76, facecolor=PANEL, edgecolor=BONE, linewidth=1.2))
            bg.text(64, y + 20, z["name"].upper(), fontsize=13, fontweight="bold", color=BONE, family="sans-serif")
            bg.text(64, y, z["subtitle"], fontsize=9, color=ASH, family="sans-serif")
            bg.add_patch(Rectangle((380, y + 4), 560, 28, facecolor=GRID, edgecolor="none"))
            bg.add_patch(Rectangle((380, y + 4), 560 * min(100, z["degraded_pct"]) / 100.0, 28,
                                   facecolor=BONE if is_ctrl else RED, edgecolor="none"))
            bg.text(962, y + 10, f"{z['degraded_pct']:.1f}%", fontsize=20, fontweight="bold",
                    color=BONE if is_ctrl else RED, family="monospace")
            bg.text(1070, y + 14, f"{z['degraded_aircraft']}/{z['unique_aircraft']}",
                    fontsize=10, color=ASH, family="monospace")

    # Bottom stamp bar
    site_url = cfg["project"].get("site_url", "").strip().replace("https://", "").rstrip("/").upper()
    bg.text(44, 34, "OPEN BASELINE · NIC<7 / NACP<8 / MLAT NACP=0 · CC BY 4.0",
            fontsize=8.2, color=ASH, family="monospace")
    bg.text(1156, 34, site_url or "OPEN DATA · PUBLIC VERIFICATION",
            fontsize=8.2, fontweight="bold", color=BONE, family="monospace", ha="right")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=200, facecolor=BG)
    plt.close(fig)


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8")) if SNAPSHOT_PATH.exists() else None
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8")) if BASELINE_PATH.exists() else None

    render_png(cfg, baseline, snapshot)
    post_text = build_post_text(cfg, baseline, snapshot)
    OUT_TXT.write_text(post_text + "\n", encoding="utf-8")
    print(f"Rendered {OUT_PNG.relative_to(ROOT)} and {OUT_TXT.relative_to(ROOT)} ({len(post_text)} chars)")


if __name__ == "__main__":
    main()
