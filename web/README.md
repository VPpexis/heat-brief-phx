# Heat Brief PHX — web

Static, planner-facing heat decision brief for **Central Phoenix** (`Central Phoenix, Phoenix, Arizona`, ~52.9 km²) across three **Study Dates** (2023-09-20, 2024-09-20, 2025-09-20; 2025-09-20 is primary).
Next.js App Router with `output: 'export'`; no server runtime, no secrets, no runtime FortyGuard calls.

## Commands

```bash
npm ci            # clean install (Node 24 / npm 11)
npm run dev       # local development (http://localhost:3000)
npm run build     # static export to web/out
npm run preview   # serve web/out on http://127.0.0.1:4173
npm run typecheck # tsc --noEmit
```

Vercel: Root Directory `web`, build command `npm run build`, output directory `out`.

## Data (schema v2.0 — `docs/data-contract.md`)

The page is generated at build time from `public/data/heat-brief-phx.json`.
All numbers on the page come from the bundle; nothing is fetched in the browser.

- `observations[]` — one scored heat field per Study Date (ascending): 5,135 tiles and four Heat Zone summaries each.
  Scores, bands and zones are computed independently per date and are relative within that date's tiles only.
- `meta` — AOI (`Central Phoenix`), `available_dates`, primary `study_date`, credits (`credits_spent` 85,820,
  `prior_credits_spent` 54,540, `total_credits_spent` 140,360), `provenance` (`heatmaps[]`, `env_params[]`,
  `satellite[]`, `heat_intelligence`), `citations` (may be empty → the citations block is hidden) and `limitations`.
- `sites[]` — Phoenix Sky Harbor International Airport (`airport`), Arizona State Capitol (`capitol`) and
  Enchanted Island Amusement Park (`amusement_park`). Top-level readings + `env` + `land_cover` (nullable) belong to the
  primary Study Date; `by_date` carries each Site's tile readings for every Study Date.
- `reference_points` — empty in v2.0; the map key and ledger only show Reference Points when the array is not empty.
- `tiles` / `zones` at top level mirror the primary observation for convenience.

`lib/data.ts` validates the whole bundle at build time and fails with the JSON path of the first problem
(for example `meta.schema_version must be 2.x`, missing observation dates, a Site missing a `by_date` entry, or a
provenance entry without an activity ID). It checks `meta.available_dates`, ascending observations, the primary-date
mirror, Sites, Reference Points, Heat Intelligence and provenance shapes; provenance credits are summed and compared
with `meta.credits_spent` (a mismatch is logged as a warning, not a failure).

`HEAT_BRIEF_DATA_PATH` can point at a fixture outside the repo for local UI work against a bundle that has not been
copied into `public/data` yet. Do not commit fixture data into `public/data`.

Satellite thumbnails live in `public/data/satellite/` and PDFs in `public/downloads/`; the UI reads their URLs from
the bundle. A Site whose satellite request failed carries `land_cover: null` and is shown as “No satellite measurement”.

### Payload note

All three observations are embedded in the exported page so switching Study Dates is instant and needs no network
request. With 5,135 tiles per date the exported `index.html` is about 6 MB uncompressed (the JSON download is the same
data, ~7.4 MB minified); gzip/brotli on any static host brings the transfer down substantially. The tile data table is
rendered only when opened and is paged at 200 rows per page, so the DOM stays small.

## Study Date UI

- `StudyDateSelector` (in the hero cartouche) is a labelled group of three `aria-pressed` buttons — one per observation
  (`2023 / Sep 20`, `2024 / Sep 20`, `2025 / Sep 20`, with the primary date named in its accessible label). A `role="status"`
  line reports the selected date and reminds the reader that Site readings stay on the primary date.
- `HeatBriefProvider` holds the selected Study Date (default `meta.study_date`) and exposes the matching observation.
- Selected date updates: map tiles, outline, legends, uniform-field notice, Heat Zones chart/table/notes, tile data
  table, and all date captions. Site comparison, environmental parameters, land cover and the Heat Intelligence Report
  stay anchored to the primary Study Date and say so.

## Map

- MapLibre GL JS is imported dynamically on the client (not in the initial JS bundle). The map is created once.
- Study Date changes call `GeoJSONSource.setData()` on the `tiles` and `aoi` sources and update the fill paint for the
  active layer (`fill-color-transition` 260 ms, 0 ms under `prefers-reduced-motion`). If the returned tile coverage
  bounds ever differ between dates, the map re-frames to the new outline; with the delivered data all three dates share
  the same grid, so the camera stays put.
- `public/maplibre/maplibre-gl-worker.mjs` is a verbatim copy of
  `node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs` (v6.23.0). Bump it whenever `maplibre-gl` is upgraded, because
  the map calls `setWorkerUrl('/maplibre/maplibre-gl-worker.mjs')`.
- Basemap: Esri World Light Gray Base raster tiles (keyless, CORS enabled). If the tile host is unreachable the heat
  layers, pins and controls keep working on a plain background and a status note appears. Attribution is shown in the
  map and footer.
- Site pins are HTML buttons with role glyphs from `lib/glyphs.ts` (aeroplane = airport, dome = capitol, ferris wheel =
  amusement park), shared with `PinBadge` in the ledger and map key.
- Tile data table: a native `<details>` whose rows render on first open and are paged (200 per page, Previous/Next,
  live range text) — the keyboard/screen-reader text equivalent of the map.

## Printable brief (`/brief/`)

`/brief/` is a self-contained 2-page Letter brief built from the same bundle: primary Study Date (2025-09-20) key
findings, Heat Zones table, Site table (including each Site's score on every Study Date), Heat Intelligence Report,
then a compact three-date comparison table, method, limitations/caveats and the 13-request provenance ledger.
Citations are omitted when `meta.citations` is empty. Export it with Playwright
(`page.pdf({ format: 'Letter', printBackground: true, preferCSSPageSize: true })`) and place the result at
`public/downloads/heat-brief-phx.pdf`, which is the target of the "Download brief (PDF)" button. The page's print CSS
(`@page { size: Letter; margin: 0.5in 0.55in }`) controls the margins.

## Design

Design plan, v2.0 iteration notes, critique and verification logs: `docs/design-plan.md`.
Typefaces: Big Shoulders Display, Overpass, Overpass Mono (self-hosted via Fontsource).
