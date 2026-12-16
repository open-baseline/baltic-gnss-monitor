#!/usr/bin/env python3
"""
Renders a crisp 1200x675 editorial PNG chart card (docs/latest_card.png)
and a ready-to-review social post draft (docs/latest_post.txt).
"""

from __future__ import annotations

import json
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

BG = "#f6f4ef"
PAPER = "#fdfcf9"
INK = "#16181c"
MUTED = "#5d626b"
LINE = "#d8d3c8"
SEVERE = "#b83227"
DEGRADED = "#c47218"
CONTROL = "#4a5a70"
CLEAN = "#2a6b5c"


def build_post_text(cfg: dict, baseline: dict | None, snapshot: dict | None) -> str:
    name = cfg["project"]["name"]
    site_url = cfg["project"].get("site_url", "").strip()

    if baseline and baseline.get("days_count", 0) >= 1:
        latest_date = baseline["date_range"][1]
        header = f"{name} · {latest_date}"
        if baseline.get("anomaly_triggered"):
            header += " [>P95]"
        lines = [header, ""]
        for z in cfg["zones"]:
            bz = baseline["zones"].get(z["id"])
            if not bz:
                continue
            if z["role"] == "control":
                lines.append(f"• {z['name']}: {bz['latest_degraded_pct']:.1f}% (n={bz['latest_unique_aircraft']})")
            else:
                lines.append(
                    f"• {z['name']}: {bz['latest_degraded_pct']:.1f}% "
                    f"(90d med {bz['median_90d_pct']:.1f}%, n={bz['latest_unique_aircraft']})"
                )
        footer = "Method & CSV (adsb.lol · ODbL 1.0):"
        if site_url:
            footer += f" {site_url}"
        lines.extend(["", footer])
        return "\n".join(lines)

    if snapshot:
        ts = snapshot["window_utc"]["end"].replace("T", " ")[:16] + "Z"
        lines = [f"{name} · {ts} (≥10k ft)", ""]
        for z in snapshot["zones"]:
            lines.append(
                f"• {z['name']}: {z['degraded_pct']:.1f}% ({z['degraded_aircraft']}/{z['unique_aircraft']})"
            )
        footer = "Method & data (adsb.lol · ODbL 1.0):"
        if site_url:
            footer += f" {site_url}"
        lines.extend(["", footer])
        return "\n".join(lines)

    return f"{name} · No data available."


def render_png(cfg: dict, baseline: dict | None, snapshot: dict | None) -> None:
    # 1200x675 px exact (12x6.75 inches @ 100 dpi, or 6x3.375 @ 200 dpi for crisp text)
    fig = plt.figure(figsize=(12, 6.75), dpi=100, facecolor=BG)
    fig.subplots_adjust(left=0.0, right=1.0, top=1.0, bottom=0.0)

    # Background canvas axes for framing/header/footer
    bg_ax = fig.add_axes([0, 0, 1, 1], facecolor=BG)
    bg_ax.set_xlim(0, 1200)
    bg_ax.set_ylim(0, 675)
    bg_ax.axis("off")

    # Top editorial black rule
    bg_ax.add_patch(Rectangle((48, 632), 1104, 4, facecolor=INK, edgecolor="none"))

    use_baseline = baseline is not None and baseline.get("days_count", 0) >= 2
    if use_baseline:
        subtitle_right = f"Daily Index · {baseline['date_range'][0]} to {baseline['date_range'][1]} ({baseline['days_count']}d)"
    elif baseline is not None and baseline.get("days_count", 0) == 1:
        subtitle_right = f"Full-Day Observation · {baseline['date_range'][0]}"
    elif snapshot is not None:
        ts = snapshot["window_utc"]["end"].replace("T", " ")[:16] + " UTC"
        subtitle_right = f"Live Snapshot · {ts}"
    else:
        subtitle_right = "No data"

    bg_ax.text(48, 608, "BALTIC SEA · GNSS INTEGRITY IN CIVIL AVIATION (≥ 10,000 FT)",
               fontsize=10, fontweight="bold", color=MUTED, family="monospace")
    bg_ax.text(1152, 608, subtitle_right, fontsize=10, color=MUTED, family="monospace", ha="right")

    bg_ax.text(48, 566, cfg["project"]["name"], fontsize=28, fontweight="bold", color=INK, family="serif")
    bg_ax.text(48, 538, "Share of unique aircraft reporting degraded GNSS (NIC < 7, NACp < 8, or MLAT fallback with NACp = 0)",
               fontsize=11.5, color="#31353d", family="sans-serif")

    bg_ax.add_patch(Rectangle((48, 522), 1104, 1, facecolor=LINE, edgecolor="none"))

    # Footer
    bg_ax.add_patch(Rectangle((48, 48), 1104, 1, facecolor=LINE, edgecolor="none"))
    bg_ax.text(48, 24, "Source: adsb.lol (ODbL 1.0) · Western control zone (Kattegat) included as baseline check",
               fontsize=9.5, color=MUTED, family="monospace")
    site_url = cfg["project"].get("site_url", "").strip()
    if site_url:
        bg_ax.text(1152, 24, site_url, fontsize=9.5, color=INK, family="monospace", ha="right")
    else:
        bg_ax.text(1152, 24, "CC BY 4.0 · Open CSV & Code", fontsize=9.5, color=MUTED, family="monospace", ha="right")

    if use_baseline:
        # Top row: 4 compact zone stat boxes; Bottom row: multi-day trend line chart
        box_w = 261
        gap = 20
        for i, z in enumerate(cfg["zones"]):
            bz = baseline["zones"].get(z["id"], {})
            x0 = 48 + i * (box_w + gap)
            is_ctrl = z["role"] == "control"
            bg_ax.add_patch(Rectangle(
                (x0, 380), box_w, 122,
                facecolor="#f8f7f3" if is_ctrl else PAPER,
                edgecolor=CONTROL if is_ctrl else LINE,
                linewidth=1.2,
                linestyle="--" if is_ctrl else "-",
            ))
            bg_ax.text(x0 + 14, 480, z["name"], fontsize=12, fontweight="bold", color=INK)
            bg_ax.text(x0 + 14, 463, z["subtitle"][:32], fontsize=8.5, color=MUTED)
            pct = bz.get("latest_degraded_pct", 0.0)
            num_c = CONTROL if is_ctrl else (SEVERE if pct >= 20 else (DEGRADED if pct >= 5 else INK))
            bg_ax.text(x0 + 14, 416, f"{pct:.1f}%", fontsize=26, fontweight="bold", color=num_c, family="monospace")
            bg_ax.text(
                x0 + 14, 392,
                f"90d med {bz.get('median_90d_pct', 0.0):.1f}% · n={bz.get('latest_unique_aircraft', 0)}",
                fontsize=9, color=MUTED, family="monospace",
            )

        ax = fig.add_axes([0.075, 0.14, 0.885, 0.37], facecolor=PAPER)
        colors = {
            "southern_baltic": SEVERE,
            "central_baltic": DEGRADED,
            "gulf_of_finland": "#2f6c80",
            "control_kattegat": CONTROL,
        }
        all_dates = sorted({r["date"] for rows in baseline["series"].values() for r in rows})
        for z in cfg["zones"]:
            rows = baseline["series"].get(z["id"], [])
            if not rows:
                continue
            xs = [all_dates.index(r["date"]) for r in rows]
            ys = [r["degraded_pct"] for r in rows]
            is_ctrl = z["role"] == "control"
            ax.plot(
                xs, ys,
                label=z["name"],
                color=colors.get(z["id"], INK),
                linewidth=1.8 if is_ctrl else 2.5,
                linestyle="--" if is_ctrl else "-",
            )
        ax.set_ylabel("Affected aircraft (%)", fontsize=9.5, color=MUTED)
        ax.set_ylim(bottom=0)
        tick_idxs = sorted({0, len(all_dates) // 2, len(all_dates) - 1})
        ax.set_xticks(tick_idxs)
        ax.set_xticklabels([all_dates[i] for i in tick_idxs], fontsize=9, family="monospace", color=MUTED)
        ax.tick_params(axis="y", labelsize=9, colors=MUTED)
        ax.grid(axis="y", color="#e8e4da", linewidth=0.9)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color(LINE)
        ax.legend(frameon=False, ncol=4, loc="upper left", fontsize=9)
    else:
        # Clean horizontal stacked bar chart (severe outage vs moderate degradation)
        zones = (
            [
                {
                    "name": z["name"],
                    "subtitle": z["subtitle"],
                    "role": z["role"],
                    "degraded_pct": baseline["zones"][z["id"]]["latest_degraded_pct"],
                    "severe_pct": baseline["zones"][z["id"]]["latest_severe_pct"],
                    "degraded_aircraft": baseline["zones"][z["id"]]["latest_degraded_aircraft"],
                    "unique_aircraft": baseline["zones"][z["id"]]["latest_unique_aircraft"],
                    "mlat_fallback_aircraft": baseline["zones"][z["id"]]["latest_mlat_fallback"],
                }
                for z in cfg["zones"]
                if z["id"] in baseline["zones"]
            ]
            if baseline and baseline.get("days_count") == 1
            else (snapshot["zones"] if snapshot else [])
        )

        # Legend pills
        bg_ax.add_patch(Rectangle((48, 492), 14, 10, facecolor=SEVERE, edgecolor="none"))
        bg_ax.text(68, 493, "Severe outage (NIC=0 or NACp=0, incl. MLAT fallback)", fontsize=9.5, color=MUTED)
        bg_ax.add_patch(Rectangle((470, 492), 14, 10, facecolor=DEGRADED, edgecolor="none"))
        bg_ax.text(490, 493, "Moderate degradation (NIC<7 or NACp<8)", fontsize=9.5, color=MUTED)
        bg_ax.add_patch(Rectangle((810, 492), 14, 10, facecolor="#e9e5dc", edgecolor=CONTROL, linestyle="--", linewidth=1))
        bg_ax.text(830, 493, "Control zone (reference)", fontsize=9.5, color=MUTED)

        row_top = 420
        row_step = 94
        bar_x = 365
        bar_w = 570
        bar_h = 34

        for idx, z in enumerate(zones):
            y = row_top - idx * row_step
            is_ctrl = z["role"] == "control"
            if is_ctrl:
                bg_ax.add_patch(Rectangle(
                    (48, y - 22), 1104, 78,
                    facecolor="#f2f1ec", edgecolor=CONTROL, linewidth=1.1, linestyle="--",
                ))

            bg_ax.text(64, y + 20, z["name"], fontsize=14, fontweight="bold", color=INK)
            bg_ax.text(64, y - 2, z["subtitle"], fontsize=9.5, color=MUTED)

            # Bar background track
            bg_ax.add_patch(Rectangle((bar_x, y), bar_w, bar_h, facecolor="#e7e3d9", edgecolor="none"))

            sev_w = bar_w * min(100.0, z["severe_pct"]) / 100.0
            mod_pct = max(0.0, z["degraded_pct"] - z["severe_pct"])
            mod_w = bar_w * min(100.0 - z["severe_pct"], mod_pct) / 100.0

            if sev_w > 0:
                bg_ax.add_patch(Rectangle((bar_x, y), sev_w, bar_h, facecolor=SEVERE, edgecolor="none"))
            if mod_w > 0:
                bg_ax.add_patch(Rectangle((bar_x + sev_w, y), mod_w, bar_h, facecolor=DEGRADED, edgecolor="none"))

            pct_color = CLEAN if is_ctrl and z["degraded_pct"] < 2.5 else (SEVERE if z["degraded_pct"] >= 20 else INK)
            bg_ax.text(bar_x + bar_w + 18, y + 12, f"{z['degraded_pct']:.1f}%",
                       fontsize=20, fontweight="bold", color=pct_color, family="monospace")
            sub = f"{z['degraded_aircraft']}/{z['unique_aircraft']} aircraft"
            if z.get("mlat_fallback_aircraft"):
                sub += f" · {z['mlat_fallback_aircraft']} MLAT"
            bg_ax.text(bar_x + bar_w + 18, y - 8, sub, fontsize=9, color=MUTED, family="monospace")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=100, facecolor=BG)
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
