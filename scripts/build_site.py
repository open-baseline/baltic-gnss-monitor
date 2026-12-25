#!/usr/bin/env python3
"""
Builds the Forensic Plate static website (docs/index.html) and Atom feed (docs/feed.xml)
from config.json, docs/data/baseline.json (if present), and docs/data/latest_snapshot.json.
Zero rounded corners, zero external runtime dependencies, zero CDN calls.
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
    {"name": "COPENHAGEN", "lon": 12.57, "lat": 55.68},
    {"name": "BORNHOLM", "lon": 14.92, "lat": 55.13},
    {"name": "KALININGRAD", "lon": 20.45, "lat": 54.71, "highlight": True},
    {"name": "GOTLAND", "lon": 18.48, "lat": 57.47},
    {"name": "STOCKHOLM", "lon": 18.07, "lat": 59.33},
    {"name": "TALLINN", "lon": 24.75, "lat": 59.44},
    {"name": "HELSINKI", "lon": 24.94, "lat": 60.17},
    {"name": "ST. PETERSBURG", "lon": 30.31, "lat": 59.93, "highlight": True, "align": "end"},
]

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>__PROJECT_NAME__ · Forensic Evidence Plate</title>
  <link rel="alternate" type="application/atom+xml" title="__PROJECT_NAME__ Feed" href="feed.xml" />
  <style>
    *, *::before, *::after {
      box-sizing: border-box;
      border-radius: 0 !important;
    }
    :root {
      --bg: #0B0C0D;
      --panel: #101214;
      --land: #16181B;
      --coast: #5E646C;
      --grid: #1E2125;
      --rule: #3A3F46;
      --bone: #ECEAE4;
      --ash: #8A9098;
      --red: #EB331E;
      --ochre: #E0A12B;
      --sans: "Helvetica Neue", Helvetica, Arial, sans-serif;
      --mono: "SF Mono", ui-monospace, Menlo, Monaco, Consolas, monospace;
    }

    html, body {
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--bone);
      font-family: var(--mono);
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
      font-variant-numeric: tabular-nums;
    }

    .shell {
      max-width: 1380px;
      margin: 0 auto;
      padding: 18px 20px 64px;
    }

    /* Top plate header bar */
    .plate-bar {
      display: grid;
      grid-template-columns: 10px 1fr auto;
      border: 1px solid var(--rule);
      background: var(--panel);
      margin-bottom: 16px;
    }
    .plate-flag { background: var(--red); }
    .plate-id {
      padding: 14px 18px;
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 10px 16px;
    }
    .plate-id h1 {
      margin: 0;
      font-family: var(--sans);
      font-size: clamp(19px, 2.4vw, 24px);
      font-weight: 700;
      letter-spacing: 0.05em;
      text-transform: uppercase;
    }
    .plate-code {
      font-size: 11px;
      letter-spacing: 0.12em;
      color: var(--ash);
      text-transform: uppercase;
    }
    .plate-readout {
      display: flex;
      flex-wrap: wrap;
      align-items: stretch;
      border-left: 1px solid var(--rule);
    }
    .plate-cell {
      padding: 10px 16px;
      border-right: 1px solid var(--grid);
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      white-space: nowrap;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .plate-cell:last-child { border-right: 0; }
    .plate-cell .lbl { font-size: 9px; color: var(--ash); margin-bottom: 2px; }
    .plate-cell .val { font-size: 14px; font-weight: 700; color: var(--bone); }
    .plate-cell .val.red { color: var(--red); }

    /* Unified Hero Events Plate */
    .hero-plate {
      border: 1px solid var(--rule);
      background: var(--bg);
      margin-bottom: 18px;
    }
    .sub-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      padding: 9px 14px;
      border-bottom: 1px solid var(--rule);
      background: var(--panel);
      font-size: 10.5px;
      letter-spacing: 0.1em;
      text-transform: uppercase;
    }
    .ash { color: var(--ash); }

    .toggle-group {
      display: flex;
      border: 1px solid var(--rule);
    }
    .tbtn {
      appearance: none;
      border: 0;
      border-right: 1px solid var(--rule);
      background: transparent;
      color: var(--ash);
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      padding: 5px 11px;
      cursor: pointer;
    }
    .tbtn:last-child { border-right: 0; }
    .tbtn:hover { color: var(--bone); background: var(--grid); }
    .tbtn.active { background: var(--bone); color: var(--bg); }

    .hero-kpi {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      border-bottom: 1px solid var(--grid);
      background: var(--panel);
    }
    .kpi-cell {
      padding: 12px 18px;
      border-right: 1px solid var(--grid);
      display: flex;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 6px 14px;
    }
    .kpi-cell:last-child { border-right: 0; }
    .kpi-num {
      font-size: clamp(24px, 2.8vw, 32px);
      font-weight: 700;
      line-height: 1;
      letter-spacing: -0.02em;
    }
    .kpi-num.red { color: var(--red); }
    .kpi-meta {
      display: flex;
      flex-direction: column;
    }
    .kpi-label {
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.09em;
      text-transform: uppercase;
      color: var(--bone);
    }
    .kpi-sub {
      font-family: var(--sans);
      font-size: 12px;
      color: var(--ash);
    }

    .legend-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 10px 22px;
      padding: 10px 16px 2px;
      font-size: 11px;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--bone);
    }
    .lg-item {
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }
    .lg-swatch {
      display: inline-block;
      width: 14px;
      height: 10px;
      flex-shrink: 0;
    }
    .lg-line {
      display: inline-block;
      width: 18px;
      height: 0;
      border-top: 2.5px solid var(--bone);
      flex-shrink: 0;
    }
    .lg-line.dashed {
      border-top-style: dashed;
    }

    .chart-wrap {
      padding: 6px 14px 6px;
      position: relative;
    }
    svg.viz {
      width: 100%;
      height: auto;
      display: block;
    }

    .explain-strip {
      padding: 12px 16px;
      border-top: 1px solid var(--rule);
      background: var(--panel);
      display: grid;
      grid-template-columns: auto 1fr;
      gap: 10px 18px;
      align-items: baseline;
    }
    .explain-tag {
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--red);
      white-space: nowrap;
    }
    .explain-text {
      font-family: var(--sans);
      font-size: 13.5px;
      color: var(--bone);
      margin: 0;
      max-width: 96ch;
    }
    .explain-text span { color: var(--ash); }

    /* Main Forensic Workspace: Map + Zones */
    .workspace {
      display: grid;
      grid-template-columns: minmax(0, 1.38fr) minmax(360px, 1fr);
      border: 1px solid var(--rule);
      background: var(--bg);
      margin-bottom: 18px;
    }
    .chart-col {
      border-right: 1px solid var(--rule);
      display: flex;
      flex-direction: column;
    }
    .chart-frame {
      flex: 1;
      background: var(--bg);
      position: relative;
    }
    #map-svg { cursor: crosshair; }

    .chart-foot {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      padding: 9px 14px;
      border-top: 1px solid var(--rule);
      background: var(--panel);
      font-size: 10px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--ash);
    }

    .matrix-col {
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .zone-strip {
      padding: 14px 18px;
      border-bottom: 1px solid var(--grid);
    }
    .zone-strip.control {
      border-top: 2px solid var(--bone);
      border-bottom: 0;
      background: var(--panel);
    }
    .zs-head {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 10px;
    }
    .zs-name {
      font-family: var(--sans);
      font-size: 14px;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }
    .zs-pct {
      font-size: 24px;
      font-weight: 700;
      line-height: 1;
    }
    .zs-pct.red { color: var(--red); }
    .zs-sub {
      font-family: var(--sans);
      font-size: 11.5px;
      color: var(--ash);
      margin: 2px 0 10px;
    }
    .bar-rail {
      height: 10px;
      background: var(--grid);
      display: flex;
      margin-bottom: 8px;
    }
    .bar-sev { background: var(--red); height: 100%; }
    .bar-deg { background: var(--ochre); height: 100%; }
    .zs-spark {
      width: 100%;
      height: 52px;
      display: block;
      margin: 6px 0 8px;
      background: #0D0F11;
      border: 1px solid var(--grid);
    }
    .zs-meta {
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 6px;
      font-size: 10.5px;
      color: var(--ash);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    .zs-meta strong { color: var(--bone); }

    .tick-row {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin: 8px 0;
    }
    .tick {
      width: 12px;
      height: 12px;
      display: inline-block;
      cursor: pointer;
    }
    .tick.sev { background: var(--red); }
    .tick.deg {
      border: 1.5px solid var(--ochre);
      background: linear-gradient(135deg, transparent 50%, var(--ochre) 50%);
    }
    .tick.nom { border: 1.5px solid var(--bone); }

    /* Table & Press Section */
    .block {
      border: 1px solid var(--rule);
      background: var(--bg);
      margin-bottom: 18px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }
    th, td {
      padding: 8px 12px;
      text-align: left;
      border-bottom: 1px solid var(--grid);
    }
    th {
      font-size: 10px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--ash);
      background: var(--panel);
      border-bottom: 1px solid var(--rule);
    }
    .sev-sq {
      display: inline-block;
      width: 8px;
      height: 8px;
      margin-right: 6px;
      vertical-align: 0;
    }

    .two-col {
      display: grid;
      grid-template-columns: 1fr 1fr;
      border: 1px solid var(--rule);
      background: var(--panel);
    }
    .col-box {
      padding: 18px 20px;
      font-family: var(--sans);
      font-size: 13.5px;
      color: var(--ash);
    }
    .col-box:first-child { border-right: 1px solid var(--rule); }
    .col-box h3 {
      margin: 0 0 10px;
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--bone);
    }
    .col-box ul { margin: 0; padding-left: 16px; }
    .col-box li { margin-bottom: 6px; }
    .col-box strong { color: var(--bone); }

    .dl-links {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 12px 0;
    }
    .dl-btn {
      display: inline-block;
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--bone);
      text-decoration: none;
      border: 1px solid var(--rule);
      padding: 6px 10px;
      background: var(--bg);
    }
    .dl-btn:hover { background: var(--bone); color: var(--bg); border-color: var(--bone); }

    .tooltip {
      position: fixed;
      pointer-events: none;
      background: #000000;
      color: var(--bone);
      border: 1px solid var(--bone);
      font-family: var(--mono);
      font-size: 11px;
      padding: 8px 10px;
      display: none;
      z-index: 30;
      line-height: 1.45;
    }

    footer {
      margin-top: 24px;
      padding-top: 12px;
      border-top: 1px solid var(--rule);
      font-size: 10.5px;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--ash);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 10px;
    }

    @media (max-width: 960px) {
      .plate-bar { grid-template-columns: 8px 1fr; }
      .plate-readout { grid-column: 1 / -1; border-left: 0; border-top: 1px solid var(--rule); }
      .hero-kpi { grid-template-columns: 1fr 1fr; }
      .workspace { grid-template-columns: 1fr; }
      .chart-col { border-right: 0; border-bottom: 1px solid var(--rule); }
      .two-col { grid-template-columns: 1fr; }
      .col-box:first-child { border-right: 0; border-bottom: 1px solid var(--rule); }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="plate-bar">
      <div class="plate-flag"></div>
      <div class="plate-id">
        <h1>__PROJECT_NAME__</h1>
        <span class="plate-code" id="plate-code">OPEN BASELINE // FORENSIC PLATE</span>
      </div>
      <div class="plate-readout" id="plate-readout"></div>
    </header>

    <!-- 1. UNIFIED EVENTS OVER TIME PLATE -->
    <section class="hero-plate">
      <div class="sub-bar">
        <span>01 // BALTIC GNSS INTERFERENCE OVER TIME</span>
        <div style="display:flex; flex-wrap:wrap; gap:8px;">
          <div class="toggle-group" id="range-toggle">
            <button class="tbtn" data-range="30">30D</button>
            <button class="tbtn" data-range="90">90D</button>
            <button class="tbtn active" data-range="all">ALL</button>
          </div>
          <div class="toggle-group" id="metric-toggle">
            <button class="tbtn active" data-mode="events">EVENTS (N / DAY)</button>
            <button class="tbtn" data-mode="share">SHARE (%)</button>
            <button class="tbtn" data-mode="zones">BY ZONE (%)</button>
          </div>
        </div>
      </div>
      <div class="hero-kpi" id="hero-kpi"></div>
      <div class="legend-bar" id="hero-legend"></div>
      <div class="chart-wrap">
        <svg id="hero-svg" class="viz" viewBox="0 0 1280 320" role="img" aria-label="Combined Baltic GNSS interference events over time"></svg>
      </div>
      <div class="explain-strip">
        <div class="explain-tag">READOUT</div>
        <p class="explain-text" id="explain-text"></p>
      </div>
    </section>

    <!-- 2. HYDROGRAPHIC PLATE + ZONE BREAKDOWN -->
    <section class="workspace">
      <div class="chart-col">
        <div class="sub-bar">
          <span>02 // HYDROGRAPHIC EVIDENCE PLATE · 54°N–61°N / 08°E–31°E</span>
          <span class="ash" id="map-status">LATEST SNAPSHOT</span>
        </div>
        <div class="chart-frame">
          <svg id="map-svg" class="viz" viewBox="0 0 840 470" role="img" aria-label="Baltic Sea monitoring zones"></svg>
        </div>
        <div class="chart-foot">
          <span id="cursor-coord">CURSOR: --.--°N  --.--°E</span>
          <span>■ SEVERE (NIC/NACP=0) · ◪ DEGRADED · □ NOMINAL</span>
        </div>
      </div>
      <div class="matrix-col">
        <div class="sub-bar">
          <span>03 // CORRIDOR BREAKDOWN</span>
          <span class="ash" id="zone-sub-tag">LATEST FULL DAY</span>
        </div>
        <div id="zone-strips"></div>
      </div>
    </section>

    <!-- 3. INDEPENDENT VERIFICATION SAMPLES -->
    <section class="block">
      <div class="sub-bar">
        <span>04 // VERIFIABLE AIRCRAFT SAMPLES (LATEST SNAPSHOT)</span>
        <span class="ash" id="sample-count"></span>
      </div>
      <div style="overflow-x: auto;">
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
      </div>
    </section>

    <!-- 4. METHODOLOGY & PRESS DATA -->
    <section class="two-col">
      <div class="col-box">
        <h3>05 // Methodology &amp; Caveats</h3>
        <ul>
          <li><strong>Combined Event Count:</strong> Daily sum of unique civil aircraft (≥ 10,000 ft) experiencing degraded GNSS (<code>NIC &lt; 7</code>, <code>NACp &lt; 8</code>, or MLAT fallback with <code>NACp = 0</code>) across all three Baltic corridors, benchmarked against the western Kattegat control zone.</li>
          <li><strong>MLAT Fallback (<code>NACp = 0</code>):</strong> Under heavy jamming, modern airliners lose GNSS position and revert to ground-based MLAT while still broadcasting <code>nac_p = 0</code>. Legacy non-ADS-B aircraft (<code>nac_p = null</code>) are excluded.</li>
          <li><strong>Traffic Volume Note:</strong> Holiday flight reductions lower absolute event counts even when jamming intensity remains high — toggle <strong>SHARE (%)</strong> above to inspect rate independent of traffic volume.</li>
          <li><strong>Limits:</strong> Raw <code>NIC/NACp</code> captures GNSS degradation and loss, but does not alone separate jamming from sophisticated spoofing.</li>
        </ul>
      </div>
      <div class="col-box">
        <h3>06 // Press &amp; Open Data (CC BY 4.0 / ODbL 1.0)</h3>
        <p style="margin:0 0 10px">
          All daily counts, rates, and baselines are published as plain static files for journalists and researchers.
          Free to reuse with attribution to <strong>__PROJECT_NAME__</strong> and <strong>adsb.lol (ODbL 1.0)</strong>.
        </p>
        <div class="dl-links">
          <a class="dl-btn" href="data/daily_metrics.csv">daily_metrics.csv</a>
          <a class="dl-btn" href="data/baseline.json">baseline.json</a>
          <a class="dl-btn" href="data/latest_snapshot.json">latest_snapshot.json</a>
          <a class="dl-btn" href="latest_card.png">latest_card.png</a>
          <a class="dl-btn" href="feed.xml">Atom feed</a>
        </div>
        <p style="margin:12px 0 0; font-size:12px;" id="attribution-line"></p>
      </div>
    </section>

    <footer>
      <span>SOURCE: ADSB.LOL (ODBL 1.0) · NATURAL EARTH 1:50M · ZERO COOKIES / ZERO TRACKERS</span>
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

    const NS = 'http://www.w3.org/2000/svg';
    const tip = document.getElementById('tooltip');

    function svgEl(tag, attrs, parent) {
      const n = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
      parent.appendChild(n);
      return n;
    }

    function fmtUtc(iso) {
      if (!iso) return '—';
      return new Date(iso).toISOString().replace('T', ' ').slice(0, 16) + 'Z';
    }

    const useBaseline = BASELINE && BASELINE.days_count >= 1;
    const targetIds = CONFIG.zones.filter(z => z.role === 'target').map(z => z.id);
    const controlId = (CONFIG.zones.find(z => z.role === 'control') || {}).id || 'control_kattegat';

    // Aggregate daily totals across all 3 Baltic corridors vs Control
    let dailyAgg = [];
    if (useBaseline) {
      const dates = [...new Set(Object.values(BASELINE.series).flat().map(r => r.date))].sort();
      dailyAgg = dates.map(date => {
        let bEvents = 0, bTotal = 0, bSevere = 0, bDrop = 0;
        for (const zid of targetIds) {
          const r = (BASELINE.series[zid] || []).find(x => x.date === date);
          if (r) {
            bEvents += r.degraded_aircraft;
            bTotal += r.unique_aircraft;
            bSevere += r.severe_aircraft;
            bDrop += r.drop_in_zone_aircraft;
          }
        }
        const cr = (BASELINE.series[controlId] || []).find(x => x.date === date);
        const cEvents = cr ? cr.degraded_aircraft : 0;
        const cTotal = cr ? cr.unique_aircraft : 0;
        return {
          date,
          bEvents,
          bTotal,
          bSevere,
          bDrop,
          bPct: bTotal ? (bEvents / bTotal) * 100 : 0,
          cEvents,
          cTotal,
          cPct: cTotal ? (cEvents / cTotal) * 100 : 0,
        };
      });
      // 7-day rolling averages
      for (let i = 0; i < dailyAgg.length; i++) {
        const win = dailyAgg.slice(Math.max(0, i - 6), i + 1);
        dailyAgg[i].bEvents7 = win.reduce((s, d) => s + d.bEvents, 0) / win.length;
        dailyAgg[i].bPct7 = win.reduce((s, d) => s + d.bPct, 0) / win.length;
      }
    }

    // Header bar
    document.getElementById('attribution-line').textContent =
      CONFIG.project.attribution + (CONFIG.project.contact ? ` · Contact: ${CONFIG.project.contact}` : '');
    document.getElementById('footer-build').textContent = 'BUILT ' + fmtUtc(new Date().toISOString());

    const readoutEl = document.getElementById('plate-readout');
    if (useBaseline) {
      const last = dailyAgg[dailyAgg.length - 1];
      document.getElementById('plate-code').textContent =
        `OPEN BASELINE // ${BASELINE.date_range[0]} → ${BASELINE.date_range[1]} (${BASELINE.days_count}D)`;
      readoutEl.innerHTML = `
        <div class="plate-cell"><span class="lbl">LATEST FULL DAY</span><span class="val">${last.date}</span></div>
        <div class="plate-cell"><span class="lbl">LATEST BALTIC</span><span class="val red">${last.bEvents.toLocaleString('en-US')} (${last.bPct.toFixed(1)}%)</span></div>
      `;
    } else if (SNAPSHOT) {
      const bEv = SNAPSHOT.zones.filter(z => z.role === 'target').reduce((s, z) => s + z.degraded_aircraft, 0);
      const bTot = SNAPSHOT.zones.filter(z => z.role === 'target').reduce((s, z) => s + z.unique_aircraft, 0);
      readoutEl.innerHTML = `
        <div class="plate-cell"><span class="lbl">SNAPSHOT</span><span class="val">${fmtUtc(SNAPSHOT.window_utc.end)}</span></div>
        <div class="plate-cell"><span class="lbl">BALTIC EVENTS</span><span class="val red">${bEv}/${bTot}</span></div>
      `;
    }

    // Hero KPI (3 clean numbers — zero redundant clutter)
    const kpiEl = document.getElementById('hero-kpi');
    const explainEl = document.getElementById('explain-text');
    let kpiStats = null;
    if (useBaseline && dailyAgg.length) {
      const sumBEvents = dailyAgg.reduce((s, d) => s + d.bEvents, 0);
      const sumBTotal = dailyAgg.reduce((s, d) => s + d.bTotal, 0);
      const sumBDrop = dailyAgg.reduce((s, d) => s + d.bDrop, 0);
      const sumCEvents = dailyAgg.reduce((s, d) => s + d.cEvents, 0);
      const sumCTotal = dailyAgg.reduce((s, d) => s + d.cTotal, 0);
      const avgDaily = Math.round(sumBEvents / dailyAgg.length);
      const bRate = sumBTotal ? (sumBEvents / sumBTotal) * 100 : 0;
      const cRate = sumCTotal ? (sumCEvents / sumCTotal) * 100 : 0;
      const dropRatio = sumBEvents ? (sumBDrop / sumBEvents) * 100 : 0;
      kpiStats = { sumBEvents, sumBTotal, sumCEvents, sumCTotal, avgDaily, bRate, cRate, dropRatio };

      kpiEl.innerHTML = `
        <div class="kpi-cell">
          <div class="kpi-num red">${sumBEvents.toLocaleString('en-US')}</div>
          <div class="kpi-meta">
            <span class="kpi-label">Baltic Events (${BASELINE.days_count}d)</span>
            <span class="kpi-sub">~${avgDaily.toLocaleString('en-US')}/day · ${bRate.toFixed(1)}% of civil flights</span>
          </div>
        </div>
        <div class="kpi-cell">
          <div class="kpi-num">${sumCEvents.toLocaleString('en-US')}</div>
          <div class="kpi-meta">
            <span class="kpi-label">Kattegat Control</span>
            <span class="kpi-sub">${cRate.toFixed(1)}% of ${sumCTotal.toLocaleString('en-US')} flights (normal sky)</span>
          </div>
        </div>
        <div class="kpi-cell">
          <div class="kpi-num">${dropRatio.toFixed(0)}%</div>
          <div class="kpi-meta">
            <span class="kpi-label">Drop-in-Zone</span>
            <span class="kpi-sub">Entered clean, lost GPS inside corridor</span>
          </div>
        </div>
      `;

      explainEl.innerHTML =
        `Daily civil airliners (≥ 10,000 ft) losing GPS integrity across the Baltic Sea (<strong>${bRate.toFixed(1)}%</strong>) vs. Kattegat control (<strong>${cRate.toFixed(1)}%</strong>).`;
    } else {
      kpiEl.innerHTML = `<div class="kpi-cell" style="grid-column:1/-1"><div class="kpi-label">Waiting for daily baseline archives</div></div>`;
      explainEl.textContent = 'Daily combined event counts appear automatically once historical days from adsb.lol are ingested.';
    }

    // Hero Chart Renderer (3 modes x 3 range windows: 30d / 90d / all)
    const heroSvg = document.getElementById('hero-svg');
    const heroLegend = document.getElementById('hero-legend');
    let currentMode = 'events';
    let currentRange = 'all';

    function slicedDaily() {
      if (currentRange === 'all') return dailyAgg;
      const k = parseInt(currentRange, 10);
      return dailyAgg.slice(-k);
    }

    function renderHeroChart(mode) {
      currentMode = mode;
      heroSvg.innerHTML = '';
      const view = slicedDaily();
      if (!useBaseline || view.length < 2) {
        heroLegend.innerHTML = '';
        const t = svgEl('text', { x: 24, y: 48, fill: '#8A9098', 'font-size': 13, 'font-family': 'monospace' }, heroSvg);
        t.textContent = 'Run Backfill Historical Baseline (≥ 2 days) to display the combined time series.';
        return;
      }

      const W = 1280, H = 320;
      const padL = 62, padR = 46, padT = 16, padB = 38;
      const cw = W - padL - padR, ch = H - padT - padB;
      const n = view.length;

      if (mode === 'events') {
        heroLegend.innerHTML = `
          <span class="lg-item"><i class="lg-swatch" style="background:#EB331E"></i>Baltic events / day (3 corridors)</span>
          <span class="lg-item"><i class="lg-line" style="border-color:#ECEAE4"></i>7-day rolling average</span>
          <span class="lg-item"><i class="lg-swatch" style="background:#ECEAE4"></i>Kattegat control (base)</span>
        `;
        const maxVal = Math.max(100, ...view.map(d => d.bEvents));
        const yTop = Math.ceil(maxVal / 100) * 100;
        const step = yTop <= 400 ? 100 : (yTop <= 1000 ? 200 : Math.ceil(yTop / 5 / 100) * 100);

        for (let v = 0; v <= yTop; v += step) {
          const y = padT + ch - (v / yTop) * ch;
          svgEl('line', { x1: padL, y1: y, x2: padL + cw, y2: y, stroke: v === 0 ? '#3A3F46' : '#1E2125', 'stroke-width': 1 }, heroSvg);
          const lbl = svgEl('text', { x: padL - 10, y: y + 4, 'text-anchor': 'end', fill: '#8A9098', 'font-size': 11, 'font-family': 'monospace' }, heroSvg);
          lbl.textContent = v.toLocaleString('en-US');
        }

        const slotW = cw / n;
        const barW = Math.max(1.2, Math.min(34, slotW * (n > 180 ? 0.92 : 0.72)));

        view.forEach((d, i) => {
          const cx = padL + (i + 0.5) * slotW;
          const bh = (d.bEvents / yTop) * ch;
          const by = padT + ch - bh;
          const bar = svgEl('rect', {
            x: cx - barW / 2, y: by, width: barW, height: Math.max(1, bh),
            fill: '#EB331E', 'fill-opacity': 0.88, style: 'cursor:pointer',
          }, heroSvg);

          const chCtrl = (d.cEvents / yTop) * ch;
          svgEl('rect', {
            x: cx - barW / 2, y: padT + ch - Math.max(1.5, chCtrl), width: barW, height: Math.max(1.5, chCtrl),
            fill: '#ECEAE4',
          }, heroSvg);

          bar.addEventListener('mouseenter', () => {
            bar.setAttribute('fill-opacity', '1');
            tip.style.display = 'block';
            tip.innerHTML = `
              <strong>${d.date}</strong><br/>
              Baltic events: <span style="color:#EB331E">${d.bEvents}</span> / ${d.bTotal} (${d.bPct.toFixed(1)}%)<br/>
              7d rolling avg: ${Math.round(d.bEvents7)} events/day<br/>
              Kattegat control: ${d.cEvents} / ${d.cTotal} (${d.cPct.toFixed(1)}%)
            `;
          });
          bar.addEventListener('mousemove', ev => {
            tip.style.left = (ev.clientX + 14) + 'px';
            tip.style.top = (ev.clientY - 12) + 'px';
          });
          bar.addEventListener('mouseleave', () => {
            bar.setAttribute('fill-opacity', '0.88');
            tip.style.display = 'none';
          });
        });

        const avgPts = view.map((d, i) => {
          const x = padL + (i + 0.5) * slotW;
          const y = padT + ch - (d.bEvents7 / yTop) * ch;
          return `${x.toFixed(1)},${y.toFixed(1)}`;
        }).join(' ');
        svgEl('polyline', { points: avgPts, fill: 'none', stroke: '#ECEAE4', 'stroke-width': 2.2 }, heroSvg);
      } else if (mode === 'share') {
        heroLegend.innerHTML = `
          <span class="lg-item"><i class="lg-swatch" style="background:#EB331E"></i>Baltic combined (%)</span>
          <span class="lg-item"><i class="lg-line dashed" style="border-color:#ECEAE4"></i>7-day rolling average</span>
          <span class="lg-item"><i class="lg-line dashed" style="border-color:#8A9098"></i>Kattegat control (%)</span>
        `;
        const yTop = 100;
        for (const v of [0, 20, 40, 60, 80, 100]) {
          const y = padT + ch - (v / yTop) * ch;
          svgEl('line', { x1: padL, y1: y, x2: padL + cw, y2: y, stroke: v === 0 ? '#3A3F46' : '#1E2125', 'stroke-width': 1 }, heroSvg);
          const lbl = svgEl('text', { x: padL - 10, y: y + 4, 'text-anchor': 'end', fill: '#8A9098', 'font-size': 11, 'font-family': 'monospace' }, heroSvg);
          lbl.textContent = v + '%';
        }
        const xAt = i => padL + (i / (n - 1)) * cw;
        const bPts = view.map((d, i) => `${xAt(i).toFixed(1)},${(padT + ch - (d.bPct / yTop) * ch).toFixed(1)}`).join(' ');
        const b7Pts = view.map((d, i) => `${xAt(i).toFixed(1)},${(padT + ch - (d.bPct7 / yTop) * ch).toFixed(1)}`).join(' ');
        const cPts = view.map((d, i) => `${xAt(i).toFixed(1)},${(padT + ch - (d.cPct / yTop) * ch).toFixed(1)}`).join(' ');

        svgEl('polyline', { points: bPts, fill: 'none', stroke: '#EB331E', 'stroke-width': n > 180 ? 1.5 : 2.6 }, heroSvg);
        svgEl('polyline', { points: b7Pts, fill: 'none', stroke: '#ECEAE4', 'stroke-width': 1.8, 'stroke-dasharray': '4 3' }, heroSvg);
        svgEl('polyline', { points: cPts, fill: 'none', stroke: '#8A9098', 'stroke-width': 1.8, 'stroke-dasharray': '6 4' }, heroSvg);
      } else {
        const zColors = {
          gulf_of_finland: '#EB331E',
          central_baltic: '#ECEAE4',
          southern_baltic: '#E0A12B',
          control_kattegat: '#8A9098',
        };
        heroLegend.innerHTML = CONFIG.zones.map(z => {
          const bz = BASELINE.zones[z.id];
          const med = bz ? ` (${bz.median_90d_pct.toFixed(0)}% med)` : '';
          const icon = z.role === 'control'
            ? `<i class="lg-line dashed" style="border-color:${zColors[z.id]}"></i>`
            : `<i class="lg-swatch" style="background:${zColors[z.id]}"></i>`;
          return `<span class="lg-item">${icon}${z.name}${med}</span>`;
        }).join('');

        const yTop = 100;
        for (const v of [0, 20, 40, 60, 80, 100]) {
          const y = padT + ch - (v / yTop) * ch;
          svgEl('line', { x1: padL, y1: y, x2: padL + cw, y2: y, stroke: v === 0 ? '#3A3F46' : '#1E2125', 'stroke-width': 1 }, heroSvg);
          const lbl = svgEl('text', { x: padL - 10, y: y + 4, 'text-anchor': 'end', fill: '#8A9098', 'font-size': 11, 'font-family': 'monospace' }, heroSvg);
          lbl.textContent = v + '%';
        }
        const dates = view.map(d => d.date);
        const dateSet = new Set(dates);
        const xAt = i => padL + (i / (dates.length - 1)) * cw;
        for (const z of CONFIG.zones) {
          const rows = (BASELINE.series[z.id] || []).filter(r => dateSet.has(r.date));
          if (rows.length < 2) continue;
          const pts = rows.map(r => `${xAt(dates.indexOf(r.date)).toFixed(1)},${(padT + ch - (r.degraded_pct / yTop) * ch).toFixed(1)}`).join(' ');
          svgEl('polyline', {
            points: pts, fill: 'none',
            stroke: zColors[z.id] || '#ECEAE4',
            'stroke-width': z.role === 'control' ? 1.8 : (n > 180 ? 1.5 : 2.5),
            'stroke-dasharray': z.role === 'control' ? '6 4' : 'none',
          }, heroSvg);
        }
      }

      // X-axis date ticks (with right-edge safe anchor so last date never clips)
      const maxTicks = 8;
      const stride = Math.max(1, Math.ceil((n - 1) / (maxTicks - 1)));
      const tickIdxs = new Set([0, n - 1]);
      for (let i = 0; i < n; i += stride) tickIdxs.add(i);
      const slotW = cw / n;
      for (const idx of [...tickIdxs].sort((a, b) => a - b)) {
        const x = mode === 'events' ? padL + (idx + 0.5) * slotW : padL + (idx / (n - 1)) * cw;
        svgEl('line', { x1: x, y1: padT + ch, x2: x, y2: padT + ch + 5, stroke: '#3A3F46', 'stroke-width': 1 }, heroSvg);
        const anchor = idx === 0 ? 'start' : (idx === n - 1 ? 'end' : 'middle');
        const lbl = svgEl('text', { x, y: padT + ch + 20, 'text-anchor': anchor, fill: '#8A9098', 'font-size': 10.5, 'font-family': 'monospace' }, heroSvg);
        lbl.textContent = n > 120 ? view[idx].date.slice(0, 7) : view[idx].date;
      }
    }

    renderHeroChart('events');
    document.querySelectorAll('#metric-toggle .tbtn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#metric-toggle .tbtn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        renderHeroChart(btn.dataset.mode);
      });
    });
    document.querySelectorAll('#range-toggle .tbtn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#range-toggle .tbtn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        currentRange = btn.dataset.range;
        renderHeroChart(currentMode);
      });
    });

    // Zone breakdown strips
    const stripsEl = document.getElementById('zone-strips');
    const stripData = useBaseline
      ? CONFIG.zones.map(z => {
          const b = BASELINE.zones[z.id];
          return {
            ...z,
            degraded_pct: b ? b.latest_degraded_pct : 0,
            severe_pct: b ? b.latest_severe_pct : 0,
            degraded_aircraft: b ? b.latest_degraded_aircraft : 0,
            unique_aircraft: b ? b.latest_unique_aircraft : 0,
            mlat_fallback_aircraft: b ? b.latest_mlat_fallback : 0,
            drop_in_zone_aircraft: b ? b.latest_drop_in_zone : 0,
            median_90d_pct: b ? b.median_90d_pct : null,
          };
        })
      : (SNAPSHOT ? SNAPSHOT.zones : []);

    document.getElementById('zone-sub-tag').textContent = useBaseline
      ? `FULL DAY · ${BASELINE.date_range[1]}`
      : 'LIVE SNAPSHOT';

    for (const z of stripData) {
      const isCtrl = z.role === 'control';
      const modPct = Math.max(0, z.degraded_pct - z.severe_pct);
      const zSeries = (useBaseline && BASELINE.series && BASELINE.series[z.id]) ? BASELINE.series[z.id] : [];
      const div = document.createElement('div');
      div.className = 'zone-strip' + (isCtrl ? ' control' : '');
      div.innerHTML = `
        <div class="zs-head">
          <span class="zs-name">${z.name}</span>
          <span class="zs-pct ${!isCtrl && z.degraded_pct >= 20 ? 'red' : ''}">${z.degraded_pct.toFixed(1)}%</span>
        </div>
        <div class="zs-sub">${z.subtitle}</div>
        <div class="bar-rail" title="Latest day: red = severe (NIC/NACp=0), ochre = moderate">
          <div class="bar-sev" style="width:${Math.min(100, z.severe_pct)}%"></div>
          <div class="bar-deg" style="width:${Math.min(100 - z.severe_pct, modPct)}%"></div>
        </div>
        <div class="zs-spark-host"></div>
        <div class="zs-meta">
          <span>EVENTS: <strong>${z.degraded_aircraft}</strong> / ${z.unique_aircraft}</span>
          <span>MLAT: <strong>${z.mlat_fallback_aircraft ?? 0}</strong></span>
          <span>${z.median_90d_pct != null ? `MEDIAN: <strong>${z.median_90d_pct.toFixed(1)}%</strong>` : `SEVERE: <strong>${z.severe_pct.toFixed(1)}%</strong>`}</span>
        </div>
      `;

      // Mini historical sparkline (fixed 0-100% scale across all 4 zones for honest visual comparison)
      if (zSeries.length >= 2) {
        const host = div.querySelector('.zs-spark-host');
        const sw = 420, sh = 54;
        const padL = 26, padR = 6, padT = 6, padB = 6;
        const iw = sw - padL - padR, ih = sh - padT - padB;
        const sp = svgEl('svg', { class: 'zs-spark', viewBox: `0 0 ${sw} ${sh}` }, host);

        // 0% and 50% subtle reference hairlines
        for (const gv of [0, 50, 100]) {
          const gy = padT + ih - (gv / 100) * ih;
          svgEl('line', { x1: padL, y1: gy, x2: sw - padR, y2: gy, stroke: '#1E2125', 'stroke-width': 0.8 }, sp);
        }
        const t100 = svgEl('text', { x: padL - 4, y: padT + 5, 'text-anchor': 'end', fill: '#5E646C', 'font-size': 7.5, 'font-family': 'monospace' }, sp);
        t100.textContent = '100';
        const t0 = svgEl('text', { x: padL - 4, y: padT + ih, 'text-anchor': 'end', fill: '#5E646C', 'font-size': 7.5, 'font-family': 'monospace' }, sp);
        t0.textContent = '0%';

        // Median dashed hairline
        if (z.median_90d_pct != null) {
          const my = padT + ih - (z.median_90d_pct / 100) * ih;
          svgEl('line', {
            x1: padL, y1: my, x2: sw - padR, y2: my,
            stroke: isCtrl ? '#5E646C' : '#8A9098',
            'stroke-width': 0.9, 'stroke-dasharray': '3 3',
          }, sp);
        }

        // Sharp 90-degree daily bars (scales smoothly from 2 days to 365+ days)
        const slot = iw / zSeries.length;
        const bw = Math.max(1.2, Math.min(14, slot * 0.72));
        zSeries.forEach((r, i) => {
          const cx = padL + (i + 0.5) * slot;
          const bh = Math.max(1, (r.degraded_pct / 100) * ih);
          const by = padT + ih - bh;
          const bar = svgEl('rect', {
            x: cx - bw / 2, y: by, width: bw, height: bh,
            fill: isCtrl ? '#ECEAE4' : '#EB331E',
            'fill-opacity': isCtrl ? 0.65 : 0.85,
            style: 'cursor:pointer',
          }, sp);
          bar.addEventListener('mouseenter', () => {
            bar.setAttribute('fill-opacity', '1');
            tip.style.display = 'block';
            tip.innerHTML = `
              <strong>${z.name} · ${r.date}</strong><br/>
              Degraded: <span style="color:${isCtrl ? '#ECEAE4' : '#EB331E'}">${r.degraded_pct.toFixed(1)}%</span> (${r.degraded_aircraft}/${r.unique_aircraft})<br/>
              Severe: ${r.severe_pct.toFixed(1)}% · MLAT: ${r.mlat_fallback_aircraft}
            `;
          });
          bar.addEventListener('mousemove', ev => {
            tip.style.left = (ev.clientX + 14) + 'px';
            tip.style.top = (ev.clientY - 12) + 'px';
          });
          bar.addEventListener('mouseleave', () => {
            bar.setAttribute('fill-opacity', isCtrl ? '0.65' : '0.85');
            tip.style.display = 'none';
          });
        });
      }

      stripsEl.appendChild(div);
    }

    // Hydrographic Evidence Map
    const mapSvg = document.getElementById('map-svg');
    const LON_MIN = 7.5, LON_MAX = 31.2, LAT_MIN = 53.6, LAT_MAX = 61.3;
    const MW = 840, MH = 470;
    const proj = (lon, lat) => [
      ((lon - LON_MIN) / (LON_MAX - LON_MIN)) * MW,
      ((LAT_MAX - lat) / (LAT_MAX - LAT_MIN)) * MH,
    ];

    for (let lon = 10; lon <= 30; lon += 4) {
      const [x] = proj(lon, LAT_MIN);
      svgEl('line', { x1: x, y1: 0, x2: x, y2: MH, stroke: '#1E2125', 'stroke-width': 1 }, mapSvg);
      const t = svgEl('text', { x: x + 4, y: MH - 6, fill: '#5E646C', 'font-size': 9.5, 'font-family': 'monospace' }, mapSvg);
      t.textContent = lon + '°E';
    }
    for (let lat = 54; lat <= 61; lat += 2) {
      const [, y] = proj(LON_MIN, lat);
      svgEl('line', { x1: 0, y1: y, x2: MW, y2: y, stroke: '#1E2125', 'stroke-width': 1 }, mapSvg);
      const t = svgEl('text', { x: 6, y: y - 4, fill: '#5E646C', 'font-size': 9.5, 'font-family': 'monospace' }, mapSvg);
      t.textContent = lat + '°N';
    }
    for (const coords of COASTLINES.polygons || []) {
      const pts = coords.map(([lo, la]) => proj(lo, la).map(n => n.toFixed(1)).join(',')).join(' ');
      svgEl('polygon', { points: pts, fill: '#16181B', stroke: '#5E646C', 'stroke-width': 0.9 }, mapSvg);
    }
    for (const z of CONFIG.zones) {
      const [x1, y1] = proj(z.bbox.lon_min, z.bbox.lat_max);
      const [x2, y2] = proj(z.bbox.lon_max, z.bbox.lat_min);
      const isCtrl = z.role === 'control';
      svgEl('rect', {
        x: x1, y: y1, width: x2 - x1, height: y2 - y1,
        fill: isCtrl ? 'rgba(236,234,228,0.03)' : 'rgba(235,51,30,0.04)',
        stroke: isCtrl ? '#ECEAE4' : '#EB331E',
        'stroke-opacity': isCtrl ? 0.55 : 0.65,
        'stroke-width': 1.1,
        'stroke-dasharray': isCtrl ? '6 4' : 'none',
      }, mapSvg);
      const lbl = svgEl('text', {
        x: x1 + 6, y: y1 + 13,
        fill: isCtrl ? '#ECEAE4' : '#EB331E',
        'font-size': 10, 'font-weight': 700, 'font-family': 'monospace',
      }, mapSvg);
      lbl.textContent = z.name.toUpperCase();
    }
    for (const c of CITIES) {
      const [x, y] = proj(c.lon, c.lat);
      svgEl('rect', { x: x - 2, y: y - 2, width: 4, height: 4, fill: c.highlight ? '#ECEAE4' : '#5E646C' }, mapSvg);
      const isEnd = c.align === 'end';
      const t = svgEl('text', {
        x: isEnd ? x - 6 : x + 6,
        y: isEnd ? y + 12 : y + 3,
        'text-anchor': isEnd ? 'end' : 'start',
        fill: c.highlight ? '#ECEAE4' : '#8A9098',
        'font-size': c.highlight ? 9.5 : 8.5,
        'font-weight': c.highlight ? 700 : 400,
        'font-family': 'monospace',
      }, mapSvg);
      t.textContent = c.name;
    }

    if (SNAPSHOT && SNAPSHOT.map_points && SNAPSHOT.map_points.length) {
      document.getElementById('map-status').textContent = `SNAPSHOT · ${fmtUtc(SNAPSHOT.window_utc.end)}`;
      const order = { clean: 0, degraded: 1, severe: 2 };
      for (const p of [...SNAPSHOT.map_points].sort((a, b) => order[a.status] - order[b.status])) {
        const [x, y] = proj(p.lon, p.lat);
        const sz = p.status === 'clean' ? 7 : 9;
        const attrs = p.status === 'severe'
          ? { x: x - sz / 2, y: y - sz / 2, width: sz, height: sz, fill: '#EB331E', stroke: '#0B0C0D', 'stroke-width': 1 }
          : (p.status === 'degraded'
            ? { x: x - sz / 2, y: y - sz / 2, width: sz, height: sz, fill: '#E0A12B', stroke: '#0B0C0D', 'stroke-width': 1 }
            : { x: x - sz / 2, y: y - sz / 2, width: sz, height: sz, fill: '#0B0C0D', stroke: '#ECEAE4', 'stroke-width': 1.4 });
        const sq = svgEl('rect', { ...attrs, style: 'cursor:pointer' }, mapSvg);
        sq.addEventListener('mouseenter', () => {
          tip.style.display = 'block';
          tip.innerHTML = `
            <strong>${p.flight || p.hex.toUpperCase()}</strong> (${p.aircraft_type || '—'})<br/>
            ALT: ${p.alt_ft.toLocaleString('en-US')} FT<br/>
            NIC: ${p.min_nic ?? '—'} · NACP: ${p.min_nac_p ?? '—'}${p.mlat_fallback ? ' · MLAT' : ''}<br/>
            ${p.status.toUpperCase()} · ${p.lat}°N ${p.lon}°E
          `;
        });
        sq.addEventListener('mousemove', ev => {
          tip.style.left = (ev.clientX + 14) + 'px';
          tip.style.top = (ev.clientY - 12) + 'px';
        });
        sq.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
      }
    }

    // Live cursor coordinates on map
    const coordEl = document.getElementById('cursor-coord');
    mapSvg.addEventListener('mousemove', ev => {
      const r = mapSvg.getBoundingClientRect();
      const fx = (ev.clientX - r.left) / r.width;
      const fy = (ev.clientY - r.top) / r.height;
      const lon = LON_MIN + fx * (LON_MAX - LON_MIN);
      const lat = LAT_MAX - fy * (LAT_MAX - LAT_MIN);
      coordEl.textContent = `CURSOR: ${lat.toFixed(2)}°N  ${lon.toFixed(2)}°E`;
    });

    // Verification samples table
    const rowsEl = document.getElementById('sample-rows');
    let sampleCount = 0;
    for (const z of (SNAPSHOT ? SNAPSHOT.zones : [])) {
      for (const s of z.affected_samples || []) {
        sampleCount++;
        const col = s.severity === 'severe' ? '#EB331E' : '#E0A12B';
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>${z.name}</td>
          <td><span class="sev-sq" style="background:${col}"></span>${s.flight}${s.mlat_fallback ? ' <span style="color:#EB331E">[MLAT]</span>' : ''}</td>
          <td>${s.hex}</td>
          <td>${s.type}</td>
          <td>${s.alt_ft.toLocaleString('en-US')} FT</td>
          <td><strong>${s.min_nic ?? '—'}</strong></td>
          <td><strong>${s.min_nac_p ?? '—'}</strong></td>
          <td>${s.lat}°N, ${s.lon}°E</td>
        `;
        rowsEl.appendChild(tr);
      }
    }
    document.getElementById('sample-count').textContent = `${sampleCount} OBSERVATIONS`;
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
        target_ids = [z["id"] for z in cfg["zones"] if z["role"] == "target"]
        ctrl_id = next((z["id"] for z in cfg["zones"] if z["role"] == "control"), "control_kattegat")
        dates = sorted({r["date"] for rows in baseline["series"].values() for r in rows}, reverse=True)[:14]
        for d in dates:
            b_ev, b_tot = 0, 0
            for zid in target_ids:
                r = next((x for x in baseline["series"].get(zid, []) if x["date"] == d), None)
                if r:
                    b_ev += r["degraded_aircraft"]
                    b_tot += r["unique_aircraft"]
            cr = next((x for x in baseline["series"].get(ctrl_id, []) if x["date"] == d), None)
            c_ev = cr["degraded_aircraft"] if cr else 0
            c_pct = cr["degraded_pct"] if cr else 0.0
            b_pct = (b_ev / b_tot * 100) if b_tot else 0.0
            summary = html.escape(
                f"Baltic Sea: {b_ev} events / {b_tot} flights ({b_pct:.1f}%) · Kattegat control: {c_ev} ({c_pct:.1f}%)"
            )
            entries.append(f"""  <entry>
    <title>{title} · {d} ({b_ev} Baltic events)</title>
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
    <title>{title} · Snapshot ({ts[:16]}Z)</title>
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
