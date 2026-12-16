#!/usr/bin/env python3
"""
Builds the static website (docs/index.html) and Atom feed (docs/feed.xml)
from config.json, docs/data/baseline.json (if present), and docs/data/latest_snapshot.json.
Zero external runtime dependencies or CDN calls.
"""

from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
COASTLINES_PATH = ROOT / "assets" / "coastlines.json"
DOCS_DIR = ROOT / "docs"
DATA_DIR = DOCS_DIR / "data"
SNAPSHOT_PATH = DATA_DIR / "latest_snapshot.json"
BASELINE_PATH = DATA_DIR / "baseline.json"
OUT_HTML = DOCS_DIR / "index.html"
OUT_FEED = DOCS_DIR / "feed.xml"

CITIES = [
    {"name": "Copenhagen", "lon": 12.57, "lat": 55.68},
    {"name": "Bornholm", "lon": 14.92, "lat": 55.13},
    {"name": "Kaliningrad", "lon": 20.45, "lat": 54.71, "highlight": True},
    {"name": "Gotland", "lon": 18.48, "lat": 57.47},
    {"name": "Stockholm", "lon": 18.07, "lat": 59.33},
    {"name": "Tallinn", "lon": 24.75, "lat": 59.44},
    {"name": "Helsinki", "lon": 24.94, "lat": 60.17},
    {"name": "St. Petersburg", "lon": 30.31, "lat": 59.93, "highlight": True},
]

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>__PROJECT_NAME__</title>
  <link rel="alternate" type="application/atom+xml" title="__PROJECT_NAME__ Feed" href="feed.xml" />
  <style>
    :root {
      --bg: #f6f4ef;
      --paper: #fdfcf9;
      --ink: #16181c;
      --muted: #5d626b;
      --line: #dcd7cc;
      --clean: #2a6b5c;
      --clean-soft: #e4f0ec;
      --degraded: #c47218;
      --degraded-soft: #faecd8;
      --severe: #b83227;
      --severe-soft: #f9e2df;
      --control: #4a5a70;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif;
      --serif: Georgia, "Times New Roman", serif;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }

    .wrap {
      max-width: 1120px;
      margin: 0 auto;
      padding: 36px 24px 72px;
    }

    header {
      border-top: 3px solid var(--ink);
      border-bottom: 1px solid var(--line);
      padding: 20px 0 22px;
      margin-bottom: 28px;
    }

    .kicker {
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      margin-bottom: 8px;
    }

    .pill {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 3px;
      font-weight: 600;
      font-size: 11px;
      background: #e9e4d9;
      color: var(--ink);
    }

    h1 {
      font-family: var(--serif);
      font-size: clamp(28px, 4vw, 40px);
      font-weight: 600;
      letter-spacing: -0.02em;
      margin: 0 0 10px;
      line-height: 1.15;
    }

    .lead {
      font-size: 15.5px;
      color: #31353d;
      max-width: 76ch;
      margin: 0;
    }

    .meta-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 16px 26px;
      margin-top: 16px;
      font-family: var(--mono);
      font-size: 12px;
      color: var(--muted);
    }

    .meta-strip strong { color: var(--ink); font-weight: 600; }

    .section-title {
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      margin: 34px 0 14px;
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
      align-items: baseline;
      border-bottom: 1px solid var(--line);
      padding-bottom: 6px;
    }

    .cards {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 16px;
    }

    .card {
      background: var(--paper);
      border: 1px solid var(--line);
      padding: 18px 18px 16px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }

    .card.control {
      border-style: dashed;
      background: #f8f7f3;
    }

    .card-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8px;
      margin-bottom: 4px;
    }

    .card h2 { font-size: 16px; margin: 0; font-weight: 650; }

    .badge {
      font-family: var(--mono);
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      padding: 2px 6px;
      border-radius: 2px;
      white-space: nowrap;
    }

    .badge.control { background: #e3e8ef; color: var(--control); }
    .badge.severe { background: var(--severe-soft); color: var(--severe); }
    .badge.degraded { background: var(--degraded-soft); color: var(--degraded); }
    .badge.clean { background: var(--clean-soft); color: var(--clean); }

    .subtitle { font-size: 12.5px; color: var(--muted); margin: 0 0 14px; }

    .big-num {
      font-family: var(--mono);
      font-size: 36px;
      font-weight: 700;
      letter-spacing: -0.03em;
      line-height: 1;
      font-variant-numeric: tabular-nums;
    }

    .big-label { font-size: 12px; color: var(--muted); margin: 4px 0 12px; }

    .bar-track {
      height: 8px;
      background: #e9e5dc;
      width: 100%;
      overflow: hidden;
      display: flex;
      margin-bottom: 12px;
    }

    .bar-severe { background: var(--severe); height: 100%; }
    .bar-degraded { background: var(--degraded); height: 100%; }

    .stats-row {
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--muted);
      border-top: 1px solid #ece8df;
      padding-top: 10px;
      font-variant-numeric: tabular-nums;
    }

    .stats-row strong { color: var(--ink); }

    .panel {
      background: var(--paper);
      border: 1px solid var(--line);
      padding: 16px;
      position: relative;
    }

    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      font-family: var(--mono);
      font-size: 12px;
      color: var(--muted);
      margin-bottom: 10px;
    }

    .dot {
      display: inline-block;
      width: 9px;
      height: 9px;
      border-radius: 50%;
      margin-right: 6px;
      vertical-align: middle;
    }

    svg.viz {
      width: 100%;
      height: auto;
      display: block;
    }

    #map-svg {
      background: #e8eef0;
      border: 1px solid #d2dbe0;
    }

    .tooltip {
      position: fixed;
      pointer-events: none;
      background: #16181c;
      color: #f6f4ef;
      font-family: var(--mono);
      font-size: 11.5px;
      padding: 8px 10px;
      border-radius: 3px;
      box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22);
      display: none;
      z-index: 20;
      line-height: 1.45;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      background: var(--paper);
      border: 1px solid var(--line);
      font-size: 13px;
    }

    th, td {
      padding: 9px 12px;
      text-align: left;
      border-bottom: 1px solid #ebe7de;
      font-variant-numeric: tabular-nums;
    }

    th {
      font-family: var(--mono);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
      background: #f2efe8;
    }

    td.mono { font-family: var(--mono); font-size: 12px; }

    .sev-dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      margin-right: 6px;
    }

    .two-col {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
    }

    @media (max-width: 820px) {
      .two-col { grid-template-columns: 1fr; }
    }

    .note-box {
      background: var(--paper);
      border: 1px solid var(--line);
      padding: 18px 20px;
      font-size: 14px;
    }

    .note-box h3 {
      font-size: 13px;
      margin: 0 0 10px;
      font-family: var(--mono);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }

    .note-box ul { margin: 0; padding-left: 18px; }
    .note-box li { margin-bottom: 6px; }

    .dl-links {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin: 12px 0;
    }

    .dl-btn {
      display: inline-block;
      font-family: var(--mono);
      font-size: 12px;
      color: var(--ink);
      text-decoration: none;
      border: 1px solid var(--ink);
      padding: 6px 11px;
      background: var(--bg);
    }

    .dl-btn:hover { background: var(--ink); color: var(--paper); }

    footer {
      margin-top: 40px;
      padding-top: 16px;
      border-top: 1px solid var(--line);
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--muted);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 10px;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="kicker">
        <span class="pill" id="mode-pill">Open Data Index</span>
        <span>GNSS Integrity · Civil Aviation ≥ 10,000 ft</span>
      </div>
      <h1>__PROJECT_NAME__</h1>
      <p class="lead">
        Continuous measurement of satellite navigation degradation (<code>NIC</code> and <code>NACp</code>)
        broadcast by civil aircraft above 10,000 ft across three Baltic Sea corridors, benchmarked against a
        western control zone over Kattegat.
      </p>
      <div class="meta-strip" id="meta-strip"></div>
    </header>

    <div class="section-title">
      <span>1 · Zone Summary</span>
      <span id="zone-note">Unique aircraft ≥ 10,000 ft · ADS-B + MLAT fallback (NACp = 0)</span>
    </div>
    <section class="cards" id="zone-cards"></section>

    <div class="section-title">
      <span>2 · Multi-Day Trend &amp; Baseline</span>
      <span id="trend-note">Daily share of affected aircraft (%)</span>
    </div>
    <section class="panel" id="trend-panel"></section>

    <div class="section-title" id="map-heading">
      <span>3 · Geographic Snapshot</span>
      <span>Hover over an aircraft for raw ADS-B parameters</span>
    </div>
    <section class="panel" id="map-panel">
      <div class="legend">
        <span><i class="dot" style="background: var(--clean)"></i>Nominal (NIC ≥ 7, NACp ≥ 8)</span>
        <span><i class="dot" style="background: var(--degraded)"></i>Degraded (NIC &lt; 7 or NACp &lt; 8)</span>
        <span><i class="dot" style="background: var(--severe)"></i>Severe outage (NIC = 0 or NACp = 0)</span>
      </div>
      <svg id="map-svg" class="viz" viewBox="0 0 960 470" role="img" aria-label="Baltic Sea monitoring zones"></svg>
    </section>

    <div class="section-title">
      <span>4 · Independent Verification · Sample Affected Aircraft</span>
      <span id="sample-count"></span>
    </div>
    <section style="overflow-x: auto;">
      <table>
        <thead>
          <tr>
            <th>Zone</th>
            <th>Callsign</th>
            <th>ICAO</th>
            <th>Type</th>
            <th>Altitude</th>
            <th>Min NIC</th>
            <th>Min NACp</th>
            <th>Position</th>
          </tr>
        </thead>
        <tbody id="sample-rows"></tbody>
      </table>
    </section>

    <div class="section-title">
      <span>5 · Data for Press &amp; Methodology</span>
      <span>Reproducible · CC BY 4.0 / ODbL 1.0</span>
    </div>
    <section class="two-col">
      <div class="note-box">
        <h3>Methodology &amp; Caveats</h3>
        <ul>
          <li><strong>ADS-B + MLAT fallback (<code>NACp = 0</code>):</strong> Under heavy interference, modern airliners lose GNSS position and fall back to ground-based MLAT while still transmitting <code>nac_p = 0</code>. Legacy non-ADS-B aircraft (<code>nac_p = null</code>) are excluded.</li>
          <li><strong>Altitude filter ≥ 10,000 ft:</strong> Removes terrain masking and airport-vicinity noise while preserving line-of-sight to ground transmitters.</li>
          <li><strong>Unique aircraft per window:</strong> Each ICAO hex is counted once per zone so a single faulty transponder cannot dominate totals.</li>
          <li><strong>Control zone (Kattegat):</strong> If the control zone rises alongside Baltic corridors, treat the spike as a feed artifact rather than RF interference.</li>
          <li><strong>Limits:</strong> Raw <code>NIC/NACp</code> captures GNSS loss and degradation but does not alone distinguish jamming from sophisticated spoofing.</li>
        </ul>
      </div>
      <div class="note-box">
        <h3>Download &amp; Verification</h3>
        <p style="margin:0 0 10px">
          All aggregated time series are published as plain files for journalists and researchers.
          Free to reuse with attribution to <strong>__PROJECT_NAME__</strong> and <strong>adsb.lol (ODbL 1.0)</strong>.
        </p>
        <div class="dl-links">
          <a class="dl-btn" href="data/daily_metrics.csv">daily_metrics.csv</a>
          <a class="dl-btn" href="data/baseline.json">baseline.json</a>
          <a class="dl-btn" href="data/latest_snapshot.json">latest_snapshot.json</a>
          <a class="dl-btn" href="latest_card.png">latest_card.png</a>
          <a class="dl-btn" href="feed.xml">Atom feed</a>
        </div>
        <p style="margin:12px 0 0; font-size:12.5px; color:var(--muted)" id="attribution-line"></p>
      </div>
    </section>

    <footer>
      <span>Underlying ADS-B data: adsb.lol (Open Database License · ODbL 1.0)</span>
      <span id="footer-build"></span>
    </footer>
  </div>

  <div class="tooltip" id="tooltip"></div>

  <script>
    const CONFIG = __CONFIG_JSON__;
    const SNAPSHOT = __SNAPSHOT_JSON__;
    const BASELINE = __BASELINE_JSON__;
    const COASTLINES = __COASTLINES_JSON__;
    const CITIES = __CITIES_JSON__;

    function fmtUtc(iso) {
      if (!iso) return '—';
      return new Date(iso).toISOString().replace('T', ' ').slice(0, 19) + ' UTC';
    }

    const useBaseline = BASELINE && BASELINE.days_count >= 1;
    document.getElementById('mode-pill').textContent = useBaseline
      ? `Daily Index · ${BASELINE.days_count} day(s)`
      : 'Live Snapshot Mode';

    document.getElementById('attribution-line').textContent =
      CONFIG.project.attribution + (CONFIG.project.contact ? ` · Contact: ${CONFIG.project.contact}` : '');
    document.getElementById('footer-build').textContent =
      'Built ' + fmtUtc(new Date().toISOString());

    // Meta strip
    const metaEl = document.getElementById('meta-strip');
    if (useBaseline) {
      metaEl.innerHTML = `
        <span>Coverage: <strong>${BASELINE.date_range[0]}</strong> → <strong>${BASELINE.date_range[1]}</strong> (${BASELINE.days_count}d)</span>
        <span>Latest full day: <strong>${BASELINE.date_range[1]}</strong></span>
        <span>Control zone: <strong>${BASELINE.control_latest_pct.toFixed(1)}%</strong></span>
        <span>Status: <strong>${BASELINE.anomaly_triggered ? 'ANOMALY ABOVE P95' : 'Within 90d range'}</strong></span>
      `;
    } else if (SNAPSHOT) {
      const totalP = SNAPSHOT.zones.reduce((s, z) => s + z.unique_aircraft, 0);
      const totalD = SNAPSHOT.zones.reduce((s, z) => s + z.degraded_aircraft, 0);
      metaEl.innerHTML = `
        <span>Snapshot window: <strong>${fmtUtc(SNAPSHOT.window_utc.start)}</strong> → <strong>${fmtUtc(SNAPSHOT.window_utc.end).slice(11)}</strong></span>
        <span>Rounds: <strong>${SNAPSHOT.snapshot_count}</strong></span>
        <span>Source: <strong>${SNAPSHOT.sources.join(', ')}</strong></span>
        <span>Valid aircraft: <strong>${totalP}</strong> (${totalD} degraded)</span>
      `;
    }

    // Zone cards (prefer daily baseline latest day if present, else live snapshot)
    const cardsEl = document.getElementById('zone-cards');
    const cardData = useBaseline
      ? CONFIG.zones.map(z => {
          const b = BASELINE.zones[z.id];
          return {
            ...z,
            degraded_pct: b ? b.latest_degraded_pct : 0,
            severe_pct: b ? b.latest_severe_pct : 0,
            degraded_aircraft: b ? b.latest_degraded_aircraft : 0,
            unique_aircraft: b ? b.latest_unique_aircraft : 0,
            mlat_fallback_aircraft: b ? b.latest_mlat_fallback : 0,
            median_90d_pct: b ? b.median_90d_pct : null,
            last_7d_avg_pct: b ? b.last_7d_avg_pct : null,
          };
        })
      : (SNAPSHOT ? SNAPSHOT.zones : []);

    for (const z of cardData) {
      const isCtrl = z.role === 'control';
      let badgeText = 'Nominal', badgeCls = 'clean';
      if (isCtrl) { badgeText = 'Control'; badgeCls = 'control'; }
      else if (z.severe_pct >= 10 || z.degraded_pct >= 20) { badgeText = 'Elevated'; badgeCls = 'severe'; }
      else if (z.degraded_pct >= 5) { badgeText = 'Noticeable'; badgeCls = 'degraded'; }

      const modPct = Math.max(0, z.degraded_pct - z.severe_pct);
      const numColor = z.degraded_pct >= 20 && !isCtrl
        ? 'var(--severe)'
        : (z.degraded_pct >= 5 && !isCtrl ? 'var(--degraded)' : 'var(--ink)');

      const baselineLine = z.median_90d_pct != null
        ? `<span>90d median: <strong>${z.median_90d_pct.toFixed(1)}%</strong></span><span>7d avg: <strong>${z.last_7d_avg_pct.toFixed(1)}%</strong></span>`
        : `<span>Severe: <strong>${z.severe_pct.toFixed(1)}%</strong></span><span>MLAT fallback: <strong>${z.mlat_fallback_aircraft ?? 0}</strong></span>`;

      const card = document.createElement('article');
      card.className = 'card' + (isCtrl ? ' control' : '');
      card.innerHTML = `
        <div>
          <div class="card-head">
            <h2>${z.name}</h2>
            <span class="badge ${badgeCls}">${badgeText}</span>
          </div>
          <p class="subtitle">${z.subtitle}</p>
          <div class="big-num" style="color:${numColor}">${z.degraded_pct.toFixed(1)}%</div>
          <div class="big-label">affected aircraft (${z.degraded_aircraft} of ${z.unique_aircraft} unique)</div>
          <div class="bar-track">
            <div class="bar-severe" style="width:${Math.min(100, z.severe_pct)}%"></div>
            <div class="bar-degraded" style="width:${Math.min(100 - z.severe_pct, modPct)}%"></div>
          </div>
        </div>
        <div class="stats-row">${baselineLine}</div>
      `;
      cardsEl.appendChild(card);
    }

    // Trend chart
    const trendPanel = document.getElementById('trend-panel');
    const NS = 'http://www.w3.org/2000/svg';
    function svgEl(tag, attrs, parent) {
      const node = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
      parent.appendChild(node);
      return node;
    }

    if (useBaseline && BASELINE.days_count >= 2) {
      const colors = {
        southern_baltic: '#b83227',
        central_baltic: '#c47218',
        gulf_of_finland: '#2f6c80',
        control_kattegat: '#4a5a70',
      };
      const legendDiv = document.createElement('div');
      legendDiv.className = 'legend';
      legendDiv.innerHTML = CONFIG.zones.map(z =>
        `<span><i class="dot" style="background:${colors[z.id] || '#333'}"></i>${z.name}</span>`
      ).join('');
      trendPanel.appendChild(legendDiv);

      const tsvg = svgEl('svg', { class: 'viz', viewBox: '0 0 960 260' }, trendPanel);
      const padL = 44, padR = 18, padT = 16, padB = 30;
      const cw = 960 - padL - padR, ch = 260 - padT - padB;
      const allDates = [...new Set(Object.values(BASELINE.series).flat().map(r => r.date))].sort();
      const maxY = Math.max(40, ...Object.values(BASELINE.series).flat().map(r => r.degraded_pct));
      const yTop = Math.ceil(maxY / 10) * 10;

      for (let g = 0; g <= 4; g++) {
        const val = (yTop / 4) * g;
        const y = padT + ch - (val / yTop) * ch;
        svgEl('line', { x1: padL, y1: y, x2: padL + cw, y2: y, stroke: '#e8e4da', 'stroke-width': 1 }, tsvg);
        const lbl = svgEl('text', { x: padL - 8, y: y + 4, 'text-anchor': 'end', fill: '#6c727a', 'font-size': 10, 'font-family': 'monospace' }, tsvg);
        lbl.textContent = Math.round(val) + '%';
      }

      for (const z of CONFIG.zones) {
        const rows = BASELINE.series[z.id] || [];
        if (rows.length < 2) continue;
        const pts = rows.map(r => {
          const i = allDates.indexOf(r.date);
          const x = padL + (i / (allDates.length - 1)) * cw;
          const y = padT + ch - (r.degraded_pct / yTop) * ch;
          return `${x.toFixed(1)},${y.toFixed(1)}`;
        }).join(' ');
        svgEl('polyline', {
          points: pts,
          fill: 'none',
          stroke: colors[z.id] || '#333',
          'stroke-width': z.role === 'control' ? 1.6 : 2.4,
          'stroke-dasharray': z.role === 'control' ? '5 4' : 'none',
        }, tsvg);
      }

      const tickIndices = [0, Math.floor((allDates.length - 1) / 2), allDates.length - 1];
      for (const idx of new Set(tickIndices)) {
        const x = padL + (idx / (allDates.length - 1)) * cw;
        const lbl = svgEl('text', { x, y: 252, 'text-anchor': 'middle', fill: '#6c727a', 'font-size': 10, 'font-family': 'monospace' }, tsvg);
        lbl.textContent = allDates[idx];
      }
    } else {
      trendPanel.innerHTML = `<p style="margin:0; font-size:13.5px; color:var(--muted)">
        Multi-day trend chart activates automatically once ≥ 2 daily archives from <code>adsblol/globe_history</code> are ingested via <code>scripts/ingest_day.py</code>.
      </p>`;
    }

    // Geographic map (from latest live snapshot)
    const svg = document.getElementById('map-svg');
    if (SNAPSHOT && SNAPSHOT.map_points && SNAPSHOT.map_points.length) {
      const LON_MIN = 7.5, LON_MAX = 31.2, LAT_MIN = 53.6, LAT_MAX = 61.3;
      const W = 960, H = 470;
      const proj = (lon, lat) => [
        ((lon - LON_MIN) / (LON_MAX - LON_MIN)) * W,
        ((LAT_MAX - lat) / (LAT_MAX - LAT_MIN)) * H,
      ];

      for (let lon = 10; lon <= 30; lon += 5) {
        const [x] = proj(lon, LAT_MIN);
        svgEl('line', { x1: x, y1: 0, x2: x, y2: H, stroke: '#d6dfe3', 'stroke-width': 1 }, svg);
        const t = svgEl('text', { x: x + 4, y: H - 6, fill: '#7d8c94', 'font-size': 10, 'font-family': 'monospace' }, svg);
        t.textContent = lon + '°E';
      }
      for (let lat = 54; lat <= 61; lat += 2) {
        const [, y] = proj(LON_MIN, lat);
        svgEl('line', { x1: 0, y1: y, x2: W, y2: y, stroke: '#d6dfe3', 'stroke-width': 1 }, svg);
        const t = svgEl('text', { x: 6, y: y - 4, fill: '#7d8c94', 'font-size': 10, 'font-family': 'monospace' }, svg);
        t.textContent = lat + '°N';
      }
      for (const coords of COASTLINES.polygons || []) {
        const pts = coords.map(([lo, la]) => proj(lo, la).map(n => n.toFixed(1)).join(',')).join(' ');
        svgEl('polygon', { points: pts, fill: '#ebe7dc', stroke: '#bfb8a8', 'stroke-width': 0.9 }, svg);
      }
      for (const z of SNAPSHOT.zones) {
        const [x1, y1] = proj(z.bbox.lon_min, z.bbox.lat_max);
        const [x2, y2] = proj(z.bbox.lon_max, z.bbox.lat_min);
        const isCtrl = z.role === 'control';
        svgEl('rect', {
          x: x1, y: y1, width: x2 - x1, height: y2 - y1,
          fill: isCtrl ? 'rgba(74,90,112,0.06)' : 'rgba(184,50,39,0.05)',
          stroke: isCtrl ? '#4a5a70' : '#7b3a32',
          'stroke-width': 1.2,
          'stroke-dasharray': isCtrl ? '5 4' : 'none',
        }, svg);
        const lbl = svgEl('text', {
          x: x1 + 6, y: y1 + 14,
          fill: isCtrl ? '#3a4a5e' : '#5e231c',
          'font-size': 11, 'font-weight': 600, 'font-family': 'monospace',
        }, svg);
        lbl.textContent = `${z.name} (${z.degraded_pct.toFixed(0)}%)`;
      }
      for (const c of CITIES) {
        const [x, y] = proj(c.lon, c.lat);
        svgEl('circle', { cx: x, cy: y, r: c.highlight ? 3.5 : 2.2, fill: c.highlight ? '#16181c' : '#6c727a' }, svg);
        const t = svgEl('text', {
          x: x + 6, y: y + 3,
          fill: c.highlight ? '#16181c' : '#5d626b',
          'font-size': c.highlight ? 11 : 10,
          'font-weight': c.highlight ? 700 : 500,
          'font-family': 'sans-serif',
        }, svg);
        t.textContent = c.name;
      }

      const order = { clean: 0, degraded: 1, severe: 2 };
      const tip = document.getElementById('tooltip');
      for (const p of [...SNAPSHOT.map_points].sort((a, b) => order[a.status] - order[b.status])) {
        const [x, y] = proj(p.lon, p.lat);
        const fill = p.status === 'severe' ? '#b83227' : (p.status === 'degraded' ? '#c47218' : '#2a6b5c');
        const circle = svgEl('circle', {
          cx: x, cy: y, r: p.status === 'clean' ? 4.0 : 5.6,
          fill, stroke: '#fdfcf9', 'stroke-width': 1.2, style: 'cursor:pointer',
        }, svg);
        circle.addEventListener('mouseenter', () => {
          tip.style.display = 'block';
          tip.innerHTML = `
            <strong>${p.flight || p.hex.toUpperCase()}</strong> (${p.aircraft_type || 'unknown'})<br/>
            Alt: ${p.alt_ft.toLocaleString('en-US')} ft<br/>
            Min NIC: ${p.min_nic ?? '—'} · Min NACp: ${p.min_nac_p ?? '—'}${p.mlat_fallback ? ' · MLAT fallback' : ''}<br/>
            ${p.status.toUpperCase()} · ${p.lat}°N, ${p.lon}°E
          `;
        });
        circle.addEventListener('mousemove', ev => {
          tip.style.left = (ev.clientX + 14) + 'px';
          tip.style.top = (ev.clientY - 12) + 'px';
        });
        circle.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
      }
    } else {
      document.getElementById('map-panel').innerHTML = '<p style="margin:0;color:var(--muted)">No live snapshot loaded.</p>';
    }

    // Verification samples table
    const rowsEl = document.getElementById('sample-rows');
    let sampleCount = 0;
    const sampleZones = SNAPSHOT ? SNAPSHOT.zones : [];
    for (const z of sampleZones) {
      for (const s of z.affected_samples || []) {
        sampleCount++;
        const color = s.severity === 'severe' ? 'var(--severe)' : 'var(--degraded)';
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>${z.name}</td>
          <td class="mono"><span class="sev-dot" style="background:${color}"></span>${s.flight}${s.mlat_fallback ? ' <span style="color:var(--severe);font-size:10px">[MLAT]</span>' : ''}</td>
          <td class="mono">${s.hex}</td>
          <td class="mono">${s.type}</td>
          <td class="mono">${s.alt_ft.toLocaleString('en-US')} ft</td>
          <td class="mono"><strong>${s.min_nic ?? '—'}</strong></td>
          <td class="mono"><strong>${s.min_nac_p ?? '—'}</strong></td>
          <td class="mono">${s.lat}°N, ${s.lon}°E</td>
        `;
        rowsEl.appendChild(tr);
      }
    }
    document.getElementById('sample-count').textContent = `${sampleCount} verifiable observations`;
  </script>
</body>
</html>
"""


def build_atom_feed(cfg: dict, baseline: dict | None, snapshot: dict | None) -> str:
    title = html.escape(cfg["project"]["name"])
    site_url = cfg["project"].get("site_url") or "https://example.invalid/"
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    entries = []
    if baseline and baseline.get("days_count", 0) >= 1:
        dates = sorted({r["date"] for rows in baseline["series"].values() for r in rows}, reverse=True)[:14]
        for d in dates:
            parts = []
            for z in cfg["zones"]:
                row = next((r for r in baseline["series"].get(z["id"], []) if r["date"] == d), None)
                if row:
                    parts.append(f"{z['name']}: {row['degraded_pct']:.1f}% ({row['degraded_aircraft']}/{row['unique_aircraft']})")
            summary = html.escape(" · ".join(parts))
            entries.append(f"""  <entry>
    <title>{title} · {d}</title>
    <id>urn:baltic-gnss:{d}</id>
    <updated>{d}T06:00:00Z</updated>
    <link href="{html.escape(site_url)}" />
    <summary>{summary}</summary>
  </entry>""")
    elif snapshot:
        ts = snapshot["window_utc"]["end"]
        parts = [f"{z['name']}: {z['degraded_pct']:.1f}% ({z['degraded_aircraft']}/{z['unique_aircraft']})" for z in snapshot["zones"]]
        summary = html.escape(" · ".join(parts))
        entries.append(f"""  <entry>
    <title>{title} · Live Snapshot ({ts[:16]}Z)</title>
    <id>urn:baltic-gnss:snapshot:{ts}</id>
    <updated>{now_iso}</updated>
    <link href="{html.escape(site_url)}" />
    <summary>{summary}</summary>
  </entry>""")

    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>{title}</title>
  <subtitle>{html.escape(cfg["project"]["tagline"])}</subtitle>
  <id>urn:baltic-gnss:feed</id>
  <updated>{now_iso}</updated>
  <link href="{html.escape(site_url)}" />
{chr(10).join(entries)}
</feed>
"""


def build() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    coastlines = json.loads(COASTLINES_PATH.read_text(encoding="utf-8"))
    snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8")) if SNAPSHOT_PATH.exists() else None
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8")) if BASELINE_PATH.exists() else None

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    proj_name = html.escape(cfg["project"]["name"])

    page = (
        HTML_TEMPLATE
        .replace("__PROJECT_NAME__", proj_name)
        .replace("__CONFIG_JSON__", json.dumps(cfg))
        .replace("__SNAPSHOT_JSON__", json.dumps(snapshot))
        .replace("__BASELINE_JSON__", json.dumps(baseline))
        .replace("__COASTLINES_JSON__", json.dumps(coastlines, separators=(",", ":")))
        .replace("__CITIES_JSON__", json.dumps(CITIES))
    )
    OUT_HTML.write_text(page, encoding="utf-8")

    feed_xml = build_atom_feed(cfg, baseline, snapshot)
    OUT_FEED.write_text(feed_xml, encoding="utf-8")

    print(f"Built {OUT_HTML.relative_to(ROOT)} ({len(page):,} bytes) and {OUT_FEED.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
