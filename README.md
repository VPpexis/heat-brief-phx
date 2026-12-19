# Heat Brief PHX

A planner-facing heat decision brief for **Central City South, Phoenix, Arizona** — built from cached FortyGuard heat, environmental, and land-cover data for **Study Date 2025-09-20**. The site is a fully static Next.js export: visitors spend **zero credits**, and the FortyGuard API key never reaches the browser or the repository.

- **Live site:** https://heat-brief-phx.vercel.app
- **Printable PDF:** https://heat-brief-phx.vercel.app/downloads/heat-brief-phx.pdf
- **Downloadable JSON bundle:** https://heat-brief-phx.vercel.app/data/heat-brief-phx.json
- **GitHub repo:** https://github.com/VPpexis/heat-brief-phx
- **Demo video (2:46, 1440×900):** [`docs/demo/heat-brief-phx-demo.mp4`](docs/demo/heat-brief-phx-demo.mp4) · [demo script](docs/demo/DEMO_SCRIPT.md)
- **Printable brief route:** https://heat-brief-phx.vercel.app/brief/

![Heat Brief PHX desktop hero](docs/screenshots/01-hero-desktop.png)

## What the brief answers

For planners and community heat advocates working in Central City South: **where was heat most severe across the AOI on the Study Date, and how do the three Sites inside it compare?**

The brief covers:

- **Interactive map** — 100 m AOI tiles with four layers: Heat Severity Score (default), Snapshot temperature, Exceedance hours, and Heat Zones; AOI outline, three Site pins, and one Reference Point; clickable tile readouts and an accessible tile data table.
- **How the three Sites compare** — Bethune Elementary (school), Matthew Henson Park / Vernell Coleman Recreation Center (park), and Buckeye/Central Ave station (transit): apparent temperature, wet-bulb temperature, relative humidity, US AQI, clear-sky solar irradiance, elevation, tile severity/band/zone, and satellite land-cover context for the school and park.
- **Heat Zones** — four KMeans clusters labelled deterministically from cluster centroids, with tile counts, mean Heat Severity Score, mean Snapshot temperature, mean Exceedance hours, and an honest empty-state for zones with no tiles.
- **Why this AOI** — sourced, caveated context separate from computed scores.
- **Heat Intelligence Report** — download link and anchor metadata; narrative context only, never a scoring input.
- **Methodology, limitations, and provenance** — score definition, bands, zone method, units and rounding, scope, limitations, data caveats, full activity/cost ledger, and citations.
- **Downloads** — 2-page PDF brief and the complete normalized/scored JSON bundle.

## What the API actually returned

The pipeline requested only the approved 8 paid activities. The heatmaps returned a **uniform coarse catalog cell** across the AOI, so the brief reports it plainly instead of inventing spatial variation:

- **131 tiles** returned, covering **~1.33 km² (~69%)** of the ~1.93 km² AOI. The western edge is not covered by returned tiles; **Bethune Elementary** falls outside returned tile coverage and is matched to the nearest tile centroid (tile `30`, ~307 m fallback). Park and transit Sites are inside returned tiles.
- **Snapshot temperature:** `38.81 °C` (`101.86 °F`) on every returned tile (API returned `average_temperature` for the 14:00 single-hour request).
- **Exceedance:** `11.0 h` strictly above `35 °C` on every returned tile.
- **Heat Severity Score:** every tile is `50.0` — band **High**.
- **Heat Zones:** KMeans collapsed to **one populated zone** (`Hot & Persistent`, 131 tiles); the other three zones have 0 tiles and render as “No tiles” / `—`.
- **Sites (environmental parameters):**

  | Site | Role | Apparent °C / °F | Wet-bulb °C | RH % | US AQI | GHI W/m² | Elevation m |
  | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
  | Bethune Elementary | School | 40.1 / 104.2 | 23.0 | 25.3 | 54.5 | 771.89 | 325 |
  | Matthew Henson Park / Vernell Coleman Rec Center | Park | 40.1 / 104.2 | 23.0 | 25.3 | 54.5 | 771.8 | 328 |
  | Buckeye/Central Ave station (B Line) | Transit | 39.7 / 103.5 | 22.7 | 24.9 | 54.5 | 771.76 | 330 |

  Each `env_params` request was anchored to the Snapshot temperature of its containing tile (`38.81 °C`), so site point cards are consistent with the mapped field. `heat_index_celsius` is excluded from headline cards and scores because the API applies the supplied anchor temperature across all 24 hours (documented caveat).

- **Satellite land cover (school + park only; transit has no paid satellite measurement):**
  - Bethune Elementary: 72.8% impervious, 5.2% vegetation, 13.2% bare, 0% water, 8.8% other.
  - Matthew Henson Park: 42.5% impervious, 47.4% vegetation, 8.7% bare, 0% water, 1.4% other (includes an open-vocabulary `sky` label).
  - Both responses reported `image_year: null` and `image_date: null`; the brief states that capture dates were unavailable.
- **Heat Intelligence Report:** 23-page vendor PDF (912,133 bytes) generated at the highest-severity tile centroid (tile `0`, `33.433951, -112.088005`, anchor temperature `101.9 °F`, analyses `environmental` + `urban`), saved as a downloadable PDF and used as narrative context only.

This is the real API output for the approved calls. No additional exploratory or paid calls were made beyond the **54,540-credit** cap. If you want spatial contrast in a later iteration, a follow-up fetch (e.g. finer granularity or another date) needs a new budget approval.

## Credits and provenance

All 8 paid activities completed (`Completed`), totaling exactly **54,540 credits**:

| Product | Activity ID | Credits |
| --- | --- | ---: |
| Heatmap — Snapshot (`tcm`, 14:00, 100 m) | `49473a6a-a9a7-4fb3-a8d2-155823791884` | 4,220 |
| Heatmap — Exceedance (`> 35 °C`, full day, 100 m) | `d5f3ccc4-5443-4617-bc46-96fc213a27ca` | 4,220 |
| Environmental parameters — Bethune Elementary | `247ff93f-7446-46f7-9ba1-7a38142f3d2c` | 2,900 |
| Environmental parameters — Matthew Henson Park | `027bd971-cec9-4da0-9bd9-139e24ee218e` | 2,900 |
| Environmental parameters — Buckeye/Central Ave station | `c688b2e4-ebc7-46a4-9cf1-fcf7e61b0c9a` | 2,900 |
| Satellite segmentation — Bethune Elementary | `c5bcc561-3341-41c2-b04a-60daeb20f8a2` | 14,400 |
| Satellite segmentation — Matthew Henson Park | `14d5cff8-7ae2-4bbf-ae13-436a23ac710a` | 14,400 |
| Heat Intelligence Report | `a54e16bb-2ce8-4c7a-9682-d7bafef01a2c` | 8,600 |
| **Total** | | **54,540** |

- Cache-first: every request is keyed by a canonical SHA-256 request hash and stored under `data/raw/`. Re-running the pipeline reuses cached responses and makes **zero paid calls**.
- Raw responses, fetched metadata, normalized bundle, satellite PNGs, and the vendor PDF are committed; the API key is not. The key is read only from `FORTYGUARD_API_KEY` or a local file path outside the repo (`FORTYGUARD_API_KEY_FILE`).
- Full pipeline details, exit codes, and resilience notes: [`pipeline/README.md`](pipeline/README.md).

## Design

Direction: **“Midday survey plate”** — a field-sheet cartouche joined to a large thermal map plate, grounded in thermal survey imagery, printed civic map sheets, and Phoenix street-signage typography. Big Shoulders Display, Overpass, and Overpass Mono (self-hosted via Fontsource); caliche/sheet/aubergine palette with an ember accent and a shared 8-stop thermal ramp. The map is the hero; the interface avoids generic dashboard/card grids and uses one bold element with disciplined support.

- Design plan, revision review, and screenshot critique log: [`docs/design-plan.md`](docs/design-plan.md)
- Frontend notes and commands: [`web/README.md`](web/README.md)
- Basemap: keyless Esri World Light Gray Base raster tiles, with attribution and a plain-background fallback if tiles fail. Heat layers, pins, and controls are local; no FortyGuard calls happen in the browser.
- Accessibility: semantic landmarks, keyboard-operable layer buttons and pins, visible focus, reduced-motion support, accessible tile data table, contrast-checked tokens, and responsive layout down to 360 px.

More screenshots: [`docs/screenshots/`](docs/screenshots/): desktop full page, mobile hero, Heat Zones layer, Why this AOI, and the two-page PDF brief.

## Repository layout

```
.
├── GLOSSARY.md                 # Shared domain language (Heat Brief, AOI, Site, Heat Severity Score, Heat Zone, ...)
├── README.md
├── docs/
│   ├── adr/0001-cache-first-static-architecture.md
│   ├── data-contract.md        # Pipeline <-> frontend JSON contract
│   ├── design-plan.md          # Frontend design plan, revisions, critique
│   ├── demo/
│   │   ├── DEMO_SCRIPT.md
│   │   └── heat-brief-phx-demo.mp4
│   └── screenshots/
├── pipeline/                   # Python: cache-first fetch, derive, export, tests
├── data/
│   ├── raw/                    # 8 cached FortyGuard responses + vendor PDF
│   └── derived/                # heat-brief-phx.json, summary.json
└── web/                        # Next.js App Router static export + MapLibre site
    ├── public/data/            # Served bundle, satellite PNGs
    ├── public/downloads/       # Generated PDF brief + vendor report
    ├── public/maplibre/        # MapLibre worker asset
    └── src/
```

## Reproduce locally

Requirements: Python 3.14 with `numpy` and `scikit-learn`; Node 24 + npm.

```powershell
# 1) Pipeline — cache-only (no key, no paid calls)
python -m unittest discover -s pipeline -p "test_*.py"
python pipeline/run.py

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
- To redeploy with the Vercel CLI from `web/`: `vercel --prod`

## Decisions and data notes

- Architecture decision: [`docs/adr/0001-cache-first-static-architecture.md`](docs/adr/0001-cache-first-static-architecture.md)
- Domain language: [`GLOSSARY.md`](GLOSSARY.md)
- Data interface and fixed rules: [`docs/data-contract.md`](docs/data-contract.md)
- Score: relative 0–100 equal-weight mean of average-rank percentiles on Snapshot temperature and Exceedance; bands Low <25, Moderate 25–<50, High 50–<75, Extreme ≥75. Exposure only — not vulnerability or health risk; comparable only within this AOI and Study Date.
- Heat Zones: KMeans (k=4) on standardized Snapshot temperature and Exceedance; collapsed to one populated cluster in this dataset.
- Units: raw API values are stored as returned (°C); the interface shows **°C first with °F secondary**.
- Why this AOI context (narrative only, with caveats and citations on the site): Maricopa County MCDPH 2025 Heat-Related Deaths Report (ZIP 85007 place-of-injury count of 26, includes downtown-west/Capitol and unhoused residents — not a neighborhood death rate); CDC/ATSDR SVI 2022 and ADHS AZSVI core-tract vulnerability; City of Phoenix *Shade Phoenix Plan* (2025) canopy findings; Valley Metro South Central Extension / City of Phoenix South Central TOD (new Buckeye/Central Ave B Line station, opened June 7, 2025).
