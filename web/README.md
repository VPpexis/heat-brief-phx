# Heat Brief PHX — web

Static, planner-facing heat decision brief for Central City South, Phoenix, Arizona.
Next.js App Router with `output: 'export'`; no server runtime, no secrets, no runtime FortyGuard calls.

## Commands

```bash
npm install
npm run dev        # local development (http://localhost:3000)
npm run build      # static export to web/out
npm run preview    # serve web/out on http://127.0.0.1:4173
npm run typecheck  # tsc --noEmit
```

Vercel: Root Directory `web`, build command `npm run build`, output directory `out`.

## Data

The page is generated at build time from `public/data/heat-brief-phx.json`
(contract: `docs/data-contract.md`). Satellite thumbnails live in
`public/data/satellite/` and PDFs in `public/downloads/`. All numbers on the page
come from the bundle; nothing is fetched in the browser.

`HEAT_BRIEF_DATA_PATH` can point at a fixture outside the repo for local UI work
against a bundle that has not been copied into `public/data` yet. Do not commit
fixture data into `public/data`.

## Map

- MapLibre GL JS is imported dynamically on the client (not in the initial JS bundle).
- `public/maplibre/maplibre-gl-worker.mjs` is a verbatim copy of
  `node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs` (v6.23.0). Bump it whenever
  `maplibre-gl` is upgraded, because the map calls `setWorkerUrl('/maplibre/maplibre-gl-worker.mjs')`.
- Basemap: Esri World Light Gray Base raster tiles (keyless, CORS enabled). If the tile
  host is unreachable the heat layers, pins and controls keep working on a plain
  background and a status note appears. Attribution is shown in the map and footer.
- The heat layers, AOI outline and pins are local GeoJSON / DOM, so no FortyGuard
  service is ever called from the browser.

## Printable brief (`/brief/`)

`/brief` is a self-contained 2-page Letter brief built from the same bundle. Export it with
Playwright (`page.pdf({ format: 'Letter', printBackground: true })`) and place the result at
`public/downloads/heat-brief-phx.pdf`, which is the target of the "Download brief (PDF)"
button. The page's print CSS (`@page { size: Letter; margin: 0.5in 0.55in }`) controls the
margins, so the default Playwright call is enough.

## Design

Design plan, revision notes and verification log: `docs/design-plan.md`.
Typefaces: Big Shoulders Display, Overpass, Overpass Mono (self-hosted via Fontsource).
