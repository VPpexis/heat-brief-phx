# Heat Brief PHX

A planner-facing heat decision brief for **Central Phoenix, Arizona** — comparing three annual snapshots (**20 September 2023, 2024, and 2025**, 14:00 MST) across Phoenix Sky Harbor International Airport, the Arizona State Capitol, and Enchanted Island Amusement Park at Encanto Park. The site is a fully static Next.js export: visitors spend **zero credits**, and the FortyGuard API key never reaches the browser or the repository.

- **Live site:** https://heat-brief-phx.vercel.app
- **Printable PDF:** https://heat-brief-phx.vercel.app/downloads/heat-brief-phx.pdf
- **Downloadable JSON bundle:** https://heat-brief-phx.vercel.app/data/heat-brief-phx.json
- **GitHub repo:** https://github.com/VPpexis/heat-brief-phx
- **Demo video:** [`docs/demo/heat-brief-phx-demo.mp4`](docs/demo/heat-brief-phx-demo.mp4) · [demo script](docs/demo/DEMO_SCRIPT.md)
- **Printable brief route:** https://heat-brief-phx.vercel.app/brief/

![Heat Brief PHX desktop hero](docs/screenshots/01-hero-desktop.png)

## What the brief answers

For planners and community heat advocates: **where was heat most severe across Central Phoenix on each Study Date, how does it vary year to year, and how do the three Sites compare?**

- **Multi-year map** — switch **2023 / 2024 / 2025** (20 September, 14:00 MST) from the Study Date selector in the hero. Each date has 5,135 100 m tiles and four layers: **Heat Severity Score** (default), **Snapshot temperature**, **Exceedance hours**, and **Heat Zones**. The map, legible legends, uniform/variation notices, tile readout/table, zone chart/table, and findings all follow the selected date. The map outline traces the exact returned tile coverage, and the camera re-frames only when coverage geometry changes.
- **How the three Sites compare** — anchored to the primary date (2025-09-20):
  - **Phoenix Sky Harbor International Airport** (Airport)
  - **Arizona State Capitol** (Capitol)
  - **Enchanted Island Amusement Park** (Amusement park)
  - Apparent temperature, wet-bulb, relative humidity, US AQI, clear-sky solar irradiance, elevation, 2025 Heat Severity Score/band/Heat Zone, and each Site's readings across all three Study Dates.
  - Satellite land-cover context for all three Sites (all three satellite requests succeeded), with raw class labels exposed and unavailable capture dates stated as null.
- **Heat Zones** — four KMeans clusters per date (computed independently), labeled from cluster centroids (Hot & Persistent, Hot & Brief, Cooler & Persistent, Cooler & Brief); table + horizontal bar chart of mean Heat Severity Score by zone, following the selected date.
- **Heat Intelligence Report** — FortyGuard vendor PDF (23 pages) anchored at the highest-severity 2025 tile; narrative context only.
- **Methodology, limitations & provenance** — score/band definitions, per-date relative caveat, units (°C first, °F secondary), limitations/data caveats, full 13-request credit ledger, and hidden-when-empty citations.
- **Downloads** — 2-page Letter PDF brief and full normalized/scored JSON bundle. The `/brief/` web view is print-optimized and includes a three-year comparison block.
- **No “Why this AOI” section** (removed by request).

## What the data actually returned

Every approved request completed. Each Study Date was scored independently (percentile ranks + KMeans within that date's tiles), so scores are comparable only within the same AOI and Study Date.

| Study Date | Tiles | Snapshot °C | Exceedance h (>35 °C) | Severity range | Bands Low / Moderate / High / Extreme | Zone tile counts (H&P / H&B / C&P / C&B) |
| --- | ---: | --- | --- | --- | --- | --- |
| 2023-09-20 | 5,135 | 36.14–36.77 | 5–6 | 0.6–75.5 | 118 / 2,423 / 2,485 / 109 | 1,476 / 2,700 / 841 / 118 |
| 2024-09-20 | 5,135 | 34.95–35.29 | 1–4 | 1.2–79.1 | 819 / 1,355 / 2,547 / 414 | 2,577 / 1,700 / 620 / 238 |
| 2025-09-20 | 5,135 | 37.93–38.83 | 9–11 | 15.4–96.0 | 801 / 1,961 / 1,577 / 796 | 797 / 966 / 944 / 2,428 |

Returned tile coverage is ~50.96 km² of the ~52.9 km² AOI; all Sites fall inside returned tiles on every date.

### Sites — primary Study Date 2025-09-20

| Site | Role | 2025 score / band / zone | Snapshot °C | Exceedance h | Apparent °C | Wet-bulb °C | RH % | AQI | GHI W/m² | Elev. m |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phoenix Sky Harbor International Airport | Airport | 38.1 Moderate / Cooler & Persistent | 38.25 | 10 | 39.7 | 22.7 | 24.9 | 54.5 | 771.31 | 342 |
| Arizona State Capitol | Capitol | 95.0 Extreme / Hot & Persistent | 38.82 | 11 | 40.1 | 23.0 | 25.3 | 54.5 | 771.81 | 335 |
| Enchanted Island Amusement Park | Amusement park | 51.5 High / Cooler & Brief | 38.72 | 9 | 39.3 | 22.5 | 24.6 | 54.5 | 771.47 | 334 |

- Env params anchors come from each Site's containing 2025 tile (`38.25`, `38.82`, `38.72 °C`). `heat_index_celsius` is excluded from headline cards/scores because the API applies the supplied anchor temperature across all 24 hours.
- **Land cover (all 3 satellites succeeded; capture dates null):**
  - **Phoenix Sky Harbor International Airport:** raw classes `runway` 21.69% + `others` 78.31%. `runway` is outside the fixed bucket vocabulary, so buckets are **Other 100%** (impervious/vegetation/bare/water 0); the raw classes and a limitation explain this honestly. Original image 91,729 B.
  - **Arizona State Capitol:** impervious 88.7%, vegetation 8.4%, bare 2.7%, other 0.2%. Image 94,220 B.
  - **Enchanted Island Amusement Park:** vegetation 65.2%, impervious 33.2%, other 1.6%. Image 127,098 B.
- **Heat Intelligence Report:** tile **84** (score 96.0 Extreme, 38.83 °C, 11 h, Hot & Persistent) at `33.429677, -112.081845`; request temperature 101.9 °F; PDF 795,644 B, 23 pages.

## Credits and provenance

New v2 requests: **13 paid activities, exactly 85,820 credits** (approved new spend, under the 100,000 cap). Prior v1 cache: 54,540 credits kept in `data/raw/` for audit (not used by the v2 bundle). **Cumulative project spend: 140,360 credits.**

| Product | Detail | Credits |
| --- | --- | ---: |
| Heatmaps — Snapshot + Exceedance | 3 dates × 2 calls × 4,220 | 25,320 |
| Environmental parameters | 3 Sites × 2,900 | 8,700 |
| Satellite segmentation | 3 Sites × 14,400 | 43,200 |
| Heat Intelligence Report | 1 × 8,600 | 8,600 |
| **v2 total** | **13 completed activities** | **85,820** |

- Every activity ID, fetched timestamp, and credit cost is in the bundle `meta.provenance` and shown in the site's provenance table. Raw responses and the vendor PDF are committed under `data/raw/`.
- Cache-first: canonical SHA-256 request keys per `(endpoint, body)`. Re-running the pipeline reuses committed responses and makes **zero paid calls**.
- The API key is never stored in the repo, bundle, cache, logs, or client; it is read from `FORTYGUARD_API_KEY` or a local file path via `FORTYGUARD_API_KEY_FILE`.
- Legacy v1 raw responses for Central City South (`bethune-elementary`, `matthew-henson-park`, `buckeye-central-station`) remain in `data/raw/` as audit history but are no longer referenced by the bundle or frontend.

## Design

Direction: **“Midday survey plate”** — a field-sheet cartouche joined to a large thermal map plate, grounded in thermal survey imagery, printed civic map sheets, and Phoenix street-signage typography. Big Shoulders Display, Overpass, and Overpass Mono (self-hosted via Fontsource); caliche/sheet/aubergine palette with an ember accent and shared 8-stop thermal ramp. The new date selector is an edition-tab strip inside the cartouche using the same tokens and hard-offset shadows.

- Design plan, revision notes, and v2 critique: [`docs/design-plan.md`](docs/design-plan.md)
- Frontend notes: [`web/README.md`](web/README.md)
- Map: MapLibre GL JS 6.23, Esri World Light Gray Base raster tiles (keyless, CORS enabled) with attribution and plain-background fallback; local GeoJSON heat layers only; MapLibre worker self-hosted.
- Accessibility: keyboard-operable date tabs/layers/pins, visible focus, `aria-pressed`, status announcements for date changes, reduced-motion support, paged tile data table (200 rows/page), contrast-checked tokens, responsive down to 360 px.
- The 5,135 tiles per date are embedded so switching dates is instant and the static bundle remains fully self-contained.

More screenshots: [`docs/screenshots/`](docs/screenshots/): desktop hero, desktop full page, mobile hero, Sites comparison, Heat Zones, 2023 view, and printable brief.

## Repository layout

```
.
├── GLOSSARY.md                 # Domain language (v2: Central Phoenix AOI, Sites, Study Dates, ...)
├── README.md
├── docs/
│   ├── adr/0001-cache-first-static-architecture.md
│   ├── data-contract.md        # Pipeline <-> frontend JSON contract (schema 2.0)
│   ├── design-plan.md          # Frontend design plan, revisions, v2 critique
│   ├── demo/
│   │   ├── DEMO_SCRIPT.md
│   │   └── heat-brief-phx-demo.mp4
│   └── screenshots/
├── pipeline/                   # Python: cache-first fetch, derive, export, tests (40 tests)
├── data/
│   ├── raw/                    # Cached FortyGuard responses (v2 + legacy v1) + vendor PDFs
│   └── derived/                # heat-brief-phx.json (schema 2.0), summary.json
└── web/                        # Next.js App Router static export + MapLibre site
    ├── public/data/            # Served bundle, 3 satellite PNGs
    ├── public/downloads/       # Generated 2-page PDF brief + vendor report
    ├── public/maplibre/        # MapLibre worker asset
    └── src/
```

## Reproduce locally

Requirements: Python 3.14 with `numpy` and `scikit-learn`; Node 24 + npm.

```powershell
# 1) Pipeline — cache-only (no key, zero paid calls)
python -m unittest discover -s pipeline -p "test_*.py"
python pipeline/run.py --offline

# Only if you intentionally change a request (cache miss = paid API call):
# $env:FORTYGUARD_API_KEY_FILE = "<local file outside the repo>"
# python pipeline/run.py

# 2) Web — static build and preview
cd web
npm ci
npm run build
npm run preview   # http://127.0.0.1:4173
```

Regenerating the PDF brief: with the site served locally (or at the deployed URL), print `/brief/` with Playwright:

```js
await page.pdf({ path: 'web/public/downloads/heat-brief-phx.pdf', format: 'Letter', printBackground: true });
```

Then re-run `npm run build` in `web/` so the PDF is copied into `web/out/downloads/`.

## Deployment

- Vercel project: `vppexis-projects/heat-brief-phx` → https://heat-brief-phx.vercel.app
- Root Directory: `web` · Framework: Next.js · Build: `npm run build` · Output: `out`
- Redeploy with Vercel CLI from `web/`: `vercel --prod`

## Decisions and data notes

- Architecture decision: [`docs/adr/0001-cache-first-static-architecture.md`](docs/adr/0001-cache-first-static-architecture.md)
- Domain language: [`GLOSSARY.md`](GLOSSARY.md)
- Data interface and fixed rules: [`docs/data-contract.md`](docs/data-contract.md)
- Heat Severity Score: per Study Date, relative 0–100 equal-weight mean of average-rank percentiles on Snapshot temperature and Exceedance; bands Low <25, Moderate 25–<50, High 50–<75, Extreme ≥75. Exposure only — not vulnerability or health risk; not comparable across dates or neighborhoods.
- Heat Zones: KMeans (k=4) on standardized Snapshot temperature and Exceedance, per Study Date; centroid-ranked labels; all four zones populated on all three dates.
- Units: raw API values stored as returned (°C); interface shows **°C first with °F secondary**.
- No external “Why this AOI” context or citations are used in v2 (`citations: []`; the UI hides the citations block when empty).
- The legacy v1 demo video is refreshed for v2 alongside this release.
