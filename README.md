# Baltic GNSS Monitor

An open, reproducible monitoring index of satellite navigation (GNSS/GPS) degradation affecting civil aviation (≥ 10,000 ft) across three Baltic Sea corridors and one western control zone.

## Methodology in brief
- **Data source:** Public ADS-B feeds and daily historical archives from [adsb.lol](https://www.adsb.lol/) (`Open Database License · ODbL 1.0`).
- **Signal measured:** Navigation Integrity Category (`NIC`) and Navigation Accuracy Category for Position (`NACp`) broadcast by aircraft transponders.
  - **Degraded:** `NIC < 7` or `NACp < 8`
  - **Severe outage:** `NIC = 0` or `NACp = 0`
  - **MLAT fallback (`NACp = 0`):** During heavy interference, modern ADS-B-equipped airliners lose GNSS position and fall back to ground-based multilateration (`mlat`) while continuing to report `nac_p = 0`. These are counted explicitly, whereas legacy non-ADS-B aircraft (`nac_p = null`) are excluded.
- **Unique aircraft:** Each ICAO hex is counted once per zone per window to avoid single faulty airframes skewing totals.
- **Control zone (Kattegat):** A western reference zone outside typical Baltic jamming footprints. If the control zone rises alongside Baltic corridors, treat the spike as a data-feed artifact rather than interference.
- **Limitations:** Raw `NIC`/`NACp` degradation captures GNSS loss/degradation well, but does not by itself separate jamming from sophisticated spoofing.

## Data for journalists and researchers
All aggregated series are published as static files in `docs/data/`:
- `docs/data/daily_metrics.csv` — daily per-zone metrics (ready for charts and spreadsheets)
- `docs/data/baseline.json` — rolling medians, 95th percentiles, and 7-day averages
- `docs/feed.xml` — Atom/RSS feed of daily updates
- `docs/latest_card.png` — 1200×675 summary chart card

## Running locally
```bash
# Run automated pipeline test
python3 tests/test_pipeline.py

# Ingest one full historical day from adsb.lol (streams without unpacking 3+ GB to disk)
python3 scripts/ingest_day.py --date 2026-12-15 --tag v2026.12.15-planes-readsb-prod-0

# Or capture a live snapshot across the four zones
python3 scripts/collect_live.py --rounds 2 --interval 15

# Build static website, RSS feed, 1200x675 chart card, and social post draft
python3 scripts/build_site.py
python3 scripts/render_card.py
```

## Licensing
- Code: MIT License.
- Underlying ADS-B data: `adsb.lol` (ODbL 1.0).
- Aggregated tables and charts: CC BY 4.0 (credit `Baltic GNSS Monitor` / `adsb.lol`).
