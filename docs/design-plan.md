# Heat Brief PHX — Design Plan

Owner: frontend + design lead (web/)
Status: v2.0 multi-year revision — built and verified against the real three-date schema 2.0 bundle. §10 records the v2.0 scope, design decisions, critique and verification; §1–§9 are the v1.0 record and are superseded by §10 where they differ (single Study Date, Why this AOI, school/park/transit roles, Reference Point).

## 1. Subject grounding

**What this is.** A one-page, static heat decision brief for planners and community heat advocates covering the ~53 km² Central Phoenix AOI on three Study Dates (20 September 2023, 2024 and 2025; 2025-09-20 is primary), each with a 14:00 MST Snapshot and exceedance threshold above 35 °C.

**What world it lives in.** Not a SaaS analytics dashboard. It belongs to three real visual traditions:

1. **Thermal survey** — satellite heat maps, infrared readouts, a continuous ramp from pale straw through ember to dusk aubergine.
2. **Civic field sheet** — the printed map plate with a cartouche (title block), neatline, legend and key in the margin, prepared by a city heat office for a meeting.
3. **Phoenix street-grid signage** — Highway Gothic lettering on street signs, bus stops and the new B Line station; a city whose geography is read through its street grid.

**Primary job of the page.** Answer "where is the heat worst on this Study Date, how do the three Sites compare, and how does this date differ from the other two?" in the first screen (map + cartouche + Study Date tabs), then let a planner verify the comparison (Sites), the grouping (Heat Zones on the selected date), the vendor narrative (Heat Intelligence Report) and the method (Methodology, limitations, provenance). A second route `/brief` gives a print-ready 2-page version for PDF export.

**Audience and tone.** Planners and advocates read on laptops and phones between meetings; FortyGuard reviewers read for rigor. Copy is plain, active, sentence case, specific. Glossary terms only (Heat Brief, AOI, Site, Study Date, Snapshot, Exceedance, Heat Severity Score, Heat Severity Band, Heat Zone, Heat Intelligence Report). No filler, no middle-dot metadata strings, no arrows on buttons.

## 2. Direction: "Midday survey plate"

The map is the hero. The opening screen is a single **field sheet**: a left **cartouche** (title, AOI, study metadata, framing, downloads) joined to a large **map plate** (layer switcher toolbar, interactive tile map, legend strip, map key) inside one ink-stroked sheet. Everything after it is quiet, ordered and data-dense, like the inside pages of a survey brief.

**The one bold element.** The thermal map plate — opaque tile fills in a single continuous "desert heat" ramp, a heavy ink AOI boundary, shape-coded pins and labels readable at every width, all framed like an instrument, not a widget. The visual risk is the combination of a cool chalk ground, aubergine ink, hard offset print shadows and tall condensed display numerals. No gradients-as-decoration, no glassmorphism, no floating cards.

**Second, deliberate contrast.** In v1 this was the full-bleed dusk-aubergine "Why this AOI" band. That section was removed by request, so in v2.0 the secondary signature is the **Study Date edition strip** inside the cartouche: three joined ink-bordered tabs carrying tall condensed display years (2023 / 2024 / 2025) over a small "Sep 20" line. Pressing one fills that tab with aubergine ink, re-colours the whole map plate and Heat Zones, and updates the status line; the dusk value survives only as ink and the Heat Intelligence cover strip.

**Shape tells you what kind of place; color tells you how hot.** Role glyphs (v2.0: airport = aeroplane, capitol = dome with pediment and columns, amusement park = ferris wheel; reference point = hollow ring, drawn only if a bundle carries Reference Points, which v2.0 does not) are always ink-on-sheet, never thermal colors. Thermal colors are reserved for heat values on the map, legend, band chips and zone swatches. Land-cover colors are semantic (impervious slate, vegetation green, bare soil tan, water blue, other warm grey) and never overlap with heat semantics.

### Draft plan (v1) → revised plan (v2): review against the brief and generic tells

| Area | Draft v1 (what I would have produced by default) | Why it fails | Revised v2 |
| --- | --- | --- | --- |
| Ground + accent | Warm cream (#F5F1E6), near-black text, terracotta accent #D97757 | Trait 1 of the AI cluster: cream + terracotta; also competes with the heat ramp | Cool saltbush-chalk ground `#E9EDE6`, warm-white sheets `#FBF9F3`, aubergine ink `#2B1B33`, ember used only as underline/selection accent |
| Display type | High-contrast serif (Instrument Serif / Fraunces) with Inter body | Serif-on-cream is the same cluster; Inter is the default | **Big Shoulders Display** (condensed, signage-derived, tall numerals) + **Overpass** (Highway Gothic lineage) for text/UI + **Overpass Mono** only for IDs and coordinates |
| Hero | Title + row of big KPI numbers + small map below | Generic KPI dashboard; brief says the map is the hero | Map plate is the opening act; the cartouche rail carries title and study metadata like a map-sheet title block |
| Sites | Three identical rounded cards with soft grey shadow | SaaS-card kit (trait 4) | One ledger sheet: three columns aligned row-for-row with CSS subgrid, thin ink column rules, no card radii/shadows; land-cover band below is deliberately asymmetric (transit has no satellite purchase and says so) |
| Section markers | Tracked ALL-CAPS eyebrows with numbered `01 / 02 / 03` | Template chrome; numbering is only valid for real sequences | No eyebrows, no decorative numbers. Headings do the work. Numbers appear only where they mean something (citation refs, bands, tile counts, coordinates) |
| Metadata | `STUDY DATE · 14:00 MST · 35 °C` middle-dot string in mono | Middle-dot metadata tell + mono everywhere tell | Definition list with label column and tabular values; mono only for activity IDs and coordinates |
| Buttons | "Download brief (PDF) →" | Arrow-appended button tell | "Download brief (PDF)", "Download data (JSON)", "Fit to AOI", "Show on map" — verb + object, no arrows |
| Headline | "Where heat hits hardest" with one accented word | Single-accented-word headline tell, vague | Plain product title "Heat Brief PHX" + AOI name; framing sentence carries the plain-language promise |
| Motion | Fade-slide-up on every section | Scattered entrance effects | One orchestrated moment: tile colors cross-fade when the reader switches layer (answers their action). Zero scroll-triggered reveals. Reduced-motion disables all of it |
| Depth | Soft blurred grey shadows | Same generic shadow on everything | Hard offset ink shadows (`4px 4px 0`) on sheets and primary buttons only; hairline ink rules inside sheets |
| Corners | 12–16px radius on everything | One radius regardless of hierarchy | Sheet 12px, controls 6px, small chips 4px, map pins fully round only where they are pills |

## 3. Token system (final)

### Color

| Token | Hex | Role |
| --- | --- | --- |
| Caliche | `#E9EDE6` | Page ground — cool, sun-bleached hardpan with a saltbush tint |
| Sheet | `#FBF9F3` | Plates, cartouche, tables, controls surface |
| Ink | `#2B1B33` | Type, AOI boundary, borders, primary buttons (aubergine-black, never #000/#111) |
| Ink soft | `#5B4A63` | Secondary text, captions (checked ≥ 4.5:1 on Sheet and Caliche) |
| Ember | `#D0432B` | Thermal ramp stop at 75, link underlines, selected-state accent |
| Dusk | `#35163F` | Editorial band background, thermal ramp end, dark-surface text swaps to Sheet |
| Marigold | `#F6C45A` | Thermal ramp mid, focus/link accent on dusk, citation markers on dusk |
| Signal teal | `#1F7F86` | Focus ring on light surfaces; "Cooler & Brief" zone |

**Thermal ramp** (single ramp shared by map, legend and CSS gradient):
`#F5E6B8` (0, straw) → `#F7D27C` (15) → `#F6B94F` (30) → `#F09434` (45) → `#E36A2B` (60) → `#D0432B` (75, ember) → `#9C2550` (88) → `#5B1C5E` (100, dusk).
Severity Score uses the fixed domain 0–100 so the four bands (Low <25, Moderate 25–<50, High 50–<75, Extreme ≥75) sit on ramp quarters. Snapshot temperature and Exceedance use the same ramp scaled to the bundle's actual tile min/max (never hardcoded). If every tile carries the same value (as in the delivered bundle), those two layers switch to one flat mid-ramp colour (`#EC8631`) and their legend states the single value instead of inventing a spread. Legend gradient and MapLibre `interpolate` expressions are generated from the same stop table.

**Heat Zone colors** (categorical, always paired with the text label):
Hot & Persistent `#5B1A52`, Hot & Brief `#C8322B`, Cooler & Persistent `#E89A2B`, Cooler & Brief `#23808A`.

**Land-cover colors** (categorical, always paired with label + %): impervious `#54495C`, vegetation `#4C8C3F`, bare `#C9A46B`, water `#4E9AC9`, other `#BDB6A8`.

**Contrast budget.** Ink on Sheet and Caliche ≥ 12:1; Ink soft on Sheet/Caliche ≥ 5.5:1; Sheet on Ink and Sheet on Dusk ≥ 11:1; Marigold on Dusk ≥ 7:1; Ink on Marigold ≥ 8:1. Ember is never used for body text on Caliche — only for fills, underlines and 2px+ strokes. All ratios verified with a script during QA.

### Type

| Face | Package | Role |
| --- | --- | --- |
| Big Shoulders Display (variable, 700–900) | `@fontsource-variable/big-shoulders-display` | Product title, section headings, lead numerals (apparent temperature, mean severity bars), zone bar values. Tall, condensed, signage-poster voice. Never used for body or labels |
| Overpass (variable, 400–800) | `@fontsource-variable/overpass` | Everything else: body, labels, buttons, table text, tags, captions. Robust, open, civic |
| Overpass Mono (variable, 400–600) | `@fontsource-variable/overpass-mono` | Activity IDs and coordinates only — strings where character-level accuracy matters |

**Scale (rem, 16px root, fluid clamp for display):** display XL `clamp(3.25rem, 6.2vw, 5.5rem)` / 0.9; h2 `clamp(2rem, 3.4vw, 3rem)` / 0.95; h3 1.375rem / 1.1; lead numeral `clamp(2.5rem, 4vw, 3.75rem)`; body 1rem / 1.55 (max 68ch); small 0.875rem; micro 0.75rem (labels, never body). Alignment: left-aligned everywhere except numerals aligned right in tables and bar-value labels set at bar ends. No justified text, no centered paragraphs.

### Layout

Max content width 1240px, 24px side padding (16px under 480px). Section rhythm: 96px desktop / 64px mobile, separated by a 2px ink rule that stops at the content edge (not full-bleed hairlines). Sheet border 2px ink; hard shadow `6px 6px 0 rgba(43,27,51,.14)`; controls 2px ink border, 2px radius 6px, hard shadow `2px 2px 0` on hover/active only.

**Hero — desktop (≥ 980px):**

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ Heat Brief PHX        Map   Sites   Heat Zones   Why this AOI   Method   [Brief] │  slim sticky bar, 2px ink underline
├──────────────────────────────────────────────────────────────────────────────────┤
│╔════════════════════════════╦═══════════════════════════════════════════════════╗│
│║ Heat Brief                 ║ [Heat Severity Score][Snapshot temperature]       ║│
│║ PHX                        ║ [Exceedance hours][Heat Zones]      [−][+][Fit]   ║│
│║ Central City South,        ╟───────────────────────────────────────────────────╢│
│║ Phoenix, Arizona           ║                                                   ║│
│║                            ║            INTERACTIVE MAP PLATE                  ║│
│║ [framing sentence]         ║   thermal tiles · ink AOI boundary · shape pins   ║│
│║                            ║   selected tile readout anchors to its tile       ║│
│║ Study Date Sat, 20 Sep 2025║                                                   ║│
│║ Snapshot   14:00 MST (UTC−7)╟───────────────────────────────────────────────────╢│
│║ Threshold  above 35 °C     ║ LEGEND: ramp + ticks     │ MAP KEY: ■ school ● park ║│
│║ Area       ≈ 1.93 km²      ║ Low | Moderate | High... │ ◆ transit ○ reference  ║│
│║ [Download brief (PDF)]     ║                                                   ║│
│║ [Download data (JSON)]     ║                                                   ║│
│║ Printable web brief        ║                                                   ║│
│╚════════════════════════════╩═══════════════════════════════════════════════════╝│
└──────────────────────────────────────────────────────────────────────────────────┘
```

**Hero — mobile (< 980px):** cartouche stacks first (title, AOI, framing, metadata as 2-col definition rows, full-width buttons), then the same plate with the layer switcher wrapping to a 2×2 grid, map at `min(62vh, 460px)` with minimum 380px, legend strip below, map key as a compact 2×2 list. Legend strip has a fixed min-height per layer so switching layers does not shift layout.

**Two-column body sections (Sites ledger, Heat Zones, Heat Intelligence, Method)** sit in the 1240px frame; the Sites ledger is `repeat(3, 1fr)` ≥ 900px, stacking to single column below. Zones: chart left (5/12) + table right (7/12), stacking below 900px.

### Interaction and motion

- Layer switcher: four `<button aria-pressed>` in a `role="group"` labelled "Map layer". Switching calls `setPaintProperty` with a 280ms fill-color transition; 0ms when `prefers-reduced-motion: reduce`. Legend and map key update in the same render.
- Tiles: hover (pointer: fine) shows a compact cursor tooltip (temperature + score); click/tap pins the full tile readout anchored to the tile centroid (clamped in the plate), with a close button; Esc closes; clicking empty map closes. Readout is an `aria-live="polite"` region. A `<details>` "Tile data table" under the legend gives every tile as an accessible table — the non-visual equivalent of the map, per MapLibre accessibility guidance.
- Markers: HTML `<button>` markers (keyboard reachable, focus ring). Collision-aware label placement tries right → left → above → below → diagonals; if nothing fits at 360px the label hides but the shape pin and the map key remain. Pointer + touch target ≥ 44px tall. Activating a Site marker scrolls to its column in the ledger and marks it selected; activating that column's "Show on map" returns to the plate, selects the pin and eases the map to the Site (duration 0 under reduced motion).
- Controls: − / + / Fit to AOI buttons (44px), built in the toolbar rather than MapLibre's default chrome. `maxBounds` = AOI padded 80% so the reader cannot get lost; Fit always restores the AOI frame with 28px padding. MapLibre attribution control stays (compact, bottom-right) with OSM + CARTO credit.
- Basemap: keyless **Esri World Light Gray Base** raster tiles (light, low-chroma, labelled; no API key; CORS enabled). The plan originally named CARTO Positron, but during build the keyless CARTO raster endpoint returned tiles stamped "API KEY REQUIRED", so it was replaced (see §8). Style is inline (no remote style JSON, no glyph dependency). If raster tiles error out, the plate keeps a chalk basemap tone, a non-blocking note appears above the canvas ("Basemap tiles are unavailable right now…"), and all local layers, markers and controls keep working (tested by blocking the tile host).
- Cross-links: Heat Zones section has "Show Heat Zones on the map" which sets the zone layer and scrolls to the plate. Heat Intelligence Report card sits on a thermal cover band.
- No other motion. Button hover changes are ≤ 120ms color/shadow shifts.

### Accessibility floor

Skip link; landmarks `header/nav/main/footer`; one `h1`; sections labelled by their `h2`; visible `:focus-visible` (3px signal teal on light, marigold on dusk/ink); `aria-pressed` on layer buttons; `aria-expanded` handled natively by `<details>`; tables with `<caption>`, `scope="col"\|"row"`; chart as `<figure>` with a real summary + the adjacent data table; decorative SVG `aria-hidden`; map region labelled with usage hint; touch targets ≥ 44px; text zoom safe (rem units, `overflow-wrap: anywhere` on IDs); never color alone.

## 4. Section-by-section notes

> v1.0 record — superseded by §10.2 for v2.0 (three Study Dates, Central Phoenix AOI, new Sites, Why this AOI removed, no Reference Point).

1. **Masthead + hero.** Slim top bar: wordmark and anchor nav (Map, Sites, Heat Zones, Why this AOI, Heat Intelligence Report, Method) + "Printable brief" link to `/brief/`. Cartouche: `h1` "Heat Brief PHX", AOI "Central City South, Phoenix, Arizona", framing sentence written from data (study date, area), four metadata rows (Study Date, Snapshot, Exceedance threshold, AOI area), two download buttons from `meta.links` + text link to `/brief/`. Map key lists the 3 Sites by shape + role + name and the Reference Point as context only.
2. **Tile map.** As above. Legend per layer: Severity (ramp, 0/25/50/75/100 ticks, four band names under their quarters, note "relative within this AOI and Study Date"); Snapshot temperature (ramp scaled to tile min/max, ticks with °C primary and °F stacked beneath; single flat colour + "38.81 °C (101.86 °F) on every tile" when uniform); Exceedance (ramp 0 → max, ticks in hours; same uniform treatment); Heat Zones (four swatches with labels and tile counts; zones without tiles are muted and read "No tiles", with a foot line explaining that one heat class covered the AOI). A calm info strip above the canvas states when all tiles returned the same heat reading.
3. **Sites comparison ("How the three Sites compare").** One ledger sheet, three columns in bundle order (school, park, transit), rows aligned by subgrid: role tag + shape, name, address, a data-driven "Outside tile coverage" note when the Site is not inside any returned tile (distance to its nearest tile centroid), "Show on map" button; then Apparent temperature (lead, big display numerals, °C first / °F second, caption "feels-like, combines heat and humidity"), Heat Severity Score (score, band chip, Heat Zone swatch + label), Snapshot temperature, Exceedance, Wet-bulb temperature, Relative humidity, US AQI, Clear-sky solar irradiance (GHI), Elevation, Anchor temperature used for the environmental request. Below, a **land-cover band**: school and park columns carry the square satellite thumbnail (hidden gracefully if the image fails), stacked horizontal bar of the five buckets with value list, raw class note in a `<details>`, and a factual image caption (when year and date are null: "Image year and capture date were not provided, so this image is not dated to the Study Date."; when a year is present: "Image year 2026. Capture date unavailable. Not a Study Date image."). Transit column states plainly that no satellite measurement was purchased for that Site. Reference Point sits as a quiet note beneath: "7th Ave & Buckeye Rd bus hub (…). Shown for context only; not a measured Site. It has no readings in this brief."
4. **Heat Zones.** Brief explanation of the labels (Hot/Cooler by centroid Snapshot temperature, Persistent/Brief by centroid Exceedance within each pair), a data-driven note when the field is uniform or zones are empty, horizontal bar chart of mean Heat Severity Score sorted descending (empty zones show "No tiles in this zone" instead of a bar), table with zone swatch, tiles, mean score, mean Snapshot temp (°C + °F), mean Exceedance, score range (empty zones show 0 tiles and "—" in muted rows), plus "Show Heat Zones on the map" button.
5. **Why this AOI.** Full-bleed dusk band; h2 in Sheet; intro line stating these facts frame the brief and are not scoring inputs; four items from `context.why_this_aoi` with marigold superscript citation links jumping to the numbered citation list in Method. Body text preserved verbatim including caveats.
6. **Heat Intelligence Report.** Light section, two columns: narrative note ("Narrative context only — never an input to the Heat Severity Score"), anchor facts computed from `heat_intelligence` + matching tile (tile ID, coordinates, Snapshot temperature °C + °F, analyses, anchor tile score/band/zone), optional generated summary as an attributed excerpt; right: report-cover panel with a thermal cover band taken from the anchor tile's ramp position, title, and "Download the Heat Intelligence Report (PDF)".
7. **Methodology, limitations and provenance.** Sub-blocks: Heat Severity Score definition + band strip; Heat Zones method; units; a callout stating scores are relative within AOI/Study Date and measure exposure only, not vulnerability or health risk; lists for `meta.limitations` and `methodology.data_caveats`; provenance table (input, activity ID in mono, credits, fetched timestamp) with credits spent from `meta.credits_spent`, study date and "Source: FortyGuard API, precomputed; this page makes no FortyGuard calls"; numbered full citation list.
8. **Footer.** Ink band: product name, one-line scope, download links, basemap credit, schema/methodology versions.

## 5. `/brief` printable route (final layout after print calibration)

> v1.0 record — the v2.0 brief (three-date summary table, 13-request provenance, no citations block, no Why this AOI) is described in §10.4.

Screen: the brief appears as Letter-size sheets on the caliche ground with a small toolbar ("Print or save as PDF", "Back to the full brief"). Print: `@page { size: Letter; margin: 0.5in 0.55in }` gives a 7.4in × 10in content box per page; ink on white, all colors exact (`print-color-adjust: exact`), chrome hidden. The screen preview uses the same type sizes as print (WYSIWYG). On phone screens the multi-column blocks stack and wide tables scroll inside the sheet. Verified with `page.pdf({ format: 'Letter', printBackground: true })` at exactly **2 pages**.

- **Page 1 (data):** masthead (title, AOI, Study Date / Snapshot / threshold / AOI), "Key findings" computed from the bundle (uniform heat reading, Site comfort readings, tile coverage + Site outside coverage, land-cover contrast), Heat Zones table with inline mean-score bars, Site readings table (all metrics single-line with °F in parentheses, Heat Zone swatch + label, land-cover percentages in fixed order, transit "Not purchased"), footnote on anchors / coverage / land-cover dating / Reference Point, and a compact "Heat Intelligence Report" block (narrative-only statement, anchor tile/coords/temperature/analyses, generated summary).
- **Page 2 (context + method):** Why this AOI with citation numbers; a one-line callout that the score is relative and exposure-only; method text (Heat Severity Score, bands line, Heat Zones, Units) in a 3-column flow; Limitations and Data caveats in 3-column lists; Provenance with two side-by-side request tables (request, activity ID, credits; total credits spent) and a one-line fetch window; Citations in three columns; footer.
- No WebGL map in the PDF; zones and bands are carried by swatch + label, and the sheet stays legible in grayscale because every color is paired with text.

## 6. Build and verification plan

- Next.js App Router static export (`output: 'export'`, `trailingSlash: true`, `images.unoptimized`), Vercel Root Directory `web`, no runtime FortyGuard calls, no secrets. Fonts self-hosted via Fontsource (no build-time network fetch).
- Bundle read at build time from `web/public/data/heat-brief-phx.json`; `HEAT_BRIEF_DATA_PATH` allows a dev fixture outside the repo while the pipeline is still running. A schema sanity check fails the build loudly if the file is missing or malformed.
- Verify: `npm run build` → `web/out/index.html`, `web/out/brief/index.html`, data/download links; static server + Playwright screenshots at 1440, 1024, 390 and 360 px; keyboard pass; console/network error check; basemap-failure fallback check; print-to-PDF of `/brief` with `page.pdf({ format: 'Letter', printBackground: true })` and a page-count check (target 2 pages); contrast script over the token pairs.

## 7. Assumptions carried into the build (resolved against the real bundle)

> v1.0 record — v2.0 assumptions are in §10.5.

- Tile polygons render as returned (no geometry rewriting); the AOI outline stays on top so the uncovered western edge reads as a coverage gap rather than a map error.
- PDFs, satellite images and the JSON bundle are produced by the pipeline under `web/public/`; download links come from `meta.links`. At the time of the final build, `web/public/data/heat-brief-phx.json`, both satellite PNGs and the Heat Intelligence Report PDF are present; `web/public/downloads/heat-brief-phx.pdf` is exported later from `/brief` by Playwright (the link is wired to `/downloads/heat-brief-phx.pdf` and currently resolves 404 until that export is copied in).
- `heat_intelligence.anchor_snapshot_temp_f` is the only temperature the contract gives in °F; the UI shows the converted °C first (38.8 °C) with the raw 101.9 °F as the secondary figure and labels it as converted.

## 8. Post-build critique — what changed after looking at screenshots

Built against the real bundle (131 tiles, uniform heat field, three empty Heat Zones, Bethune outside tile coverage). Changes made during the critique loop:

1. **Map host collapsed to 300px.** MapLibre's `.maplibregl-map { position: relative }` won over `.map-canvas { position: absolute }` once library CSS landed after the global sheet, so the container had zero height. Fixed with a higher-specificity selector (`.map-canvas-wrap > .map-canvas`), restoring the intended flex height (≈520px desktop).
2. **CARTO raster tiles watermarked.** The "keyless" CARTO light_all endpoint returned 200 responses with an "API KEY REQUIRED" stamp. Downloaded candidates (CARTO 1x/2x/nolabels, Esri Light Gray, Esri Street, OSM) and inspected them; switched the basemap to **Esri World Light Gray Base** (clean, labelled, CORS `*`, no key) with full attribution in the map control and footer. Also lowered `maxZoom` to 17.5 to limit raster upscaling above the tiles' native z16.
3. **Uniform data, honest layers.** With every tile at 38.81 °C / 11.0 h / score 50.0, a ramp scaled to min–max would have shown ticks like 38.7–38.9 °C (invented spread). `computeDomains` now reports uniform domains; temperature and exceedance layers paint one flat mid-ramp colour, and their legends show the single value ("38.81 °C (101.86 °F) on every tile") with an explanatory line. Severity keeps its fixed 0–100 ramp (50.0 lands at the middle), the zone legend marks three zones "No tiles" and explains the collapse, and the same facts appear as computed notes in the Heat Zones section, the method section and the brief's key findings.
4. **Zone table clipped at desktop width.** Numeric header cells inherited `white-space: nowrap`, pushing the last two columns out of view. Header cells now wrap, padding is trimmed, and the table fits its column at 1440px without sideways scroll (mobile still scrolls inside the table region).
5. **Map key cramped in two columns.** Moved to a single-column list; legend strip ratio adjusted to 1.2fr / 0.85fr. On phones it sits below the legend with the same list.
6. **Notice strip too long.** Shortened the uniform-field notice to two lines and dropped the redundant "tile table lists every reading" clause.
7. **Scroll targets hid under the sticky header.** `Show on map` / `Show Heat Zones on the map` landed the plate top at y=24 under the 58px sticky header. Added `scroll-margin-top: 88px` for `#map-plate` (and site columns) on desktop; verified targets land at y=88, clear of the header.
8. **Mobile pin labels.** With 14px fit padding on narrow canvases and slightly smaller labels, the reference label now stays visible at 360px; the transit label can still hide at 360px when it would collide with the Reference Point pin, and the always-visible map key names all four markers. No label overlaps at 390, 820 or 1440.
9. **Tile data table was 4,800px tall when opened.** Constrained it to a 420px scrolling region with a sticky header, keeping the page length stable.
10. **Land-cover details.** Satellite PNGs are square (395×395), so thumbnails became 1:1 (max 264px) instead of 16:10 crops. With `image_year` and `image_date` null the caption reads "Image year and capture date were not provided, so this image is not dated to the Study Date." instead of implying study-date imagery. The park's open-vocabulary `sky` class shows up in the raw-class list under "Other".
11. **Bethune Elementary outside coverage.** The ledger computes point-in-tile coverage from the bundle and adds a dashed "Outside tile coverage" note naming tile 30 and the ~306 m centroid distance, matching the provenance methodology.
12. **Method section balance + wording.** AOI scope moved to the right column to reduce dead space; "tiles 131" pill wording fixed to "131 tiles"; analyses read "Environmental and urban" (only the first item capitalised); stray space before a period after the AOI centre fixed; citation refs grouped with `white-space: nowrap` so `[4]` no longer orphans on a line by itself.
13. **Brief went from 5 pages to 2.** Fixed a table/note overlap in the zones block (note stacked under the table), moved the Heat Intelligence Report summary to page 1 in a two-column block, switched to single-line temperature cells, 3-column dense lists for limitations/caveats/method, two side-by-side provenance tables (dropping per-row fetch times in favour of a computed fetch window) and a tighter type scale. Print-emulated sheet heights at a 710px content box: 894px and 931px against a 960px budget; Playwright PDF export confirms 2 pages with content starting at x=40pt / y=729pt (margins honoured).
14. **`/brief` overflowed on phones** (498px wide at 360px): added a screen-only ≤700px stack of multi-column blocks and in-sheet horizontal scrolling for wide tables; the page now fits 360px exactly while print is untouched.
15. **Accessibility pass results:** all 19 token contrast pairs pass (lowest text pair 6.80:1 for soft ink on caliche; focus teal 3.99:1 on caliche); first Tab lands on the skip link; layer buttons switch with Enter and show a 3px teal focus outline; pin buttons are keyboard-operable and carry `aria-pressed`; Escape closes the tile readout; reduced-motion makes layer switches and camera moves instant; basemap failure keeps tiles, pins and controls working with a status message.

## 9. Verification log

> v1.0 record — v2.0 verification is in §10.6.

- `npm run build` (Next 16.5.3, Turbopack, static export) — passes; writes `web/out/index.html`, `web/out/brief/index.html`, `out/data/**`, `out/downloads/fortyguard-heat-intelligence-report.pdf`, `out/maplibre/maplibre-gl-worker.mjs`.
- `npm run typecheck` (`tsc --noEmit`) — clean.
- Playwright (Chrome channel) against the exported site served by `scripts/serve-out.mjs`: hero, layers, tile hover + pinned readout, Escape, pin → site scroll/focus, `Show on map`, `Show Heat Zones on the map`, tile table, basemap-blocked fallback, reduced-motion — all behave; no console errors (only expected `ERR_ABORTED` for out-of-view tiles during camera moves).
- Responsive widths checked: 1440, 1200, 820, 390, 360; no horizontal overflow at any width on `/` or `/brief/`.
- `/brief/` PDF via `page.pdf({ format: 'Letter', printBackground: true })` — 2 pages, text within margins; verified page count and first/last text positions with pdfjs.
- Fonts self-hosted via Fontsource (`Big Shoulders Display Variable`, `Overpass Variable`, `Overpass Mono Variable`) — all report loaded; no build-time font fetch.
- Known outstanding item: `/downloads/heat-brief-phx.pdf` (subject of the "Download brief (PDF)" button) is not yet in `web/public/downloads/` — it is produced by exporting `/brief/` with Playwright and copying the result there; until then that one link returns 404.

## 10. v2.0 multi-year iteration (schema 2.0 — delivered three-date bundle)

Built and verified against the real schema 2.0 bundle: `web/public/data/heat-brief-phx.json` (19.14 MB pretty-printed; ~7.4 MB minified), three observations of 5,135 tiles each, three Sites, three satellite PNGs, `citations: []`, no `context`.

### 10.1 What changed in scope

| v1.0 | v2.0 |
| --- | --- |
| Central City South, 1.93 km², one Study Date (2025-09-20), one uniform heat field | Central Phoenix, 52.9 km², three Study Dates (2023/2024/2025, 20 Sep, primary 2025-09-20), every date varied, all four Heat Zones populated on every date |
| Sites: school, park, transit (transit had no satellite) | Sites: Phoenix Sky Harbor International Airport (airport), Arizona State Capitol (capitol), Enchanted Island Amusement Park (amusement park); `by_date` readings per Site per Study Date; all three satellites delivered (land_cover nullable by contract) |
| 7 provenance rows | 13 provenance rows (6 heatmaps, 3 env_params, 3 satellites, 1 report) = 85,820 new credits; prior v1 54,540 kept as an archive note; 140,360 total |
| Why this AOI dusk band with citations | Removed by request; `citations` may be empty and the citations block is hidden when it is |
| Reference Point shown on map, key and ledger | `reference_points: []`; glyph, key row and ledger note only render when the array is not empty |
| Single-observation facts (uniform field, zone collapse, coverage gap) | Computed per Study Date: uniform notice, zone-collapse notes, coverage and outside-Site notes run against the selected or primary observation, and are omitted when the data has nothing to report |

### 10.2 Design plan for the new UI pieces

**Study Date edition strip (hero signature).** Inside the cartouche, after the framing sentence and before the metadata list: a small label row ("Study Date" + "Switches the map, Heat Zones and tile readings"), then three joined tabs (`role="group"` labelled by the label). Each tab is a native button with `aria-pressed`, a two-line face — Big Shoulders Display year at 1.75rem over a 0.6875rem "Sep 20" line — and an `aria-label` carrying the full date ("September 20, 2025, primary Study Date"). Layout is a 3-column grid in a 2px ink frame with a hard 3px offset shadow, matching the survey-plate controls; the pressed tab is ink with sheet numerals, hover is caliche, and the focus ring is 3px signal teal offset 2px outside the tab (no `overflow: hidden` on the frame, so the ring is never clipped). Below it a `role="status"` line: "Showing September 20, 2025, the primary Study Date." or "Showing September 20, 2023. Site readings stay on September 20, 2025." — visible context and the polite live announcement in one element. Minimum tab height 58px; three columns fit down to 360px (measured 34–326px inside a 360px viewport). "Sep 20" is deliberately not a middle-dot metadata string.

**Hero metadata** is static and states scope: Study Dates ("Sep 20 in 2023, 2024 and 2025"), Snapshot ("14:00 MST (UTC−7)"), Exceedance threshold ("Above 35 °C (95 °F)"), AOI area ("About 52.90 km²"). The selected date lives in the pressed tab and the status line, so nothing is duplicated.

**Sites ledger** stays anchored to the primary Study Date and says so in the section lede and column notes. Added per-column sub-block "Heat readings by Study Date": a compact 4-column table (Date | Score + band | Snapshot °C | Exceedance h) with the 2025 primary row on a caliche band with an ink edge; `.site-col` subgrid span goes 11 → 12 so all three columns stay row-aligned. Land-cover band renamed "Land cover at the Sites"; copy and per-Site columns are computed (all measured / partial / none). `land_cover: null` renders a hatched column: "No satellite measurement. The satellite land-cover request for this Site did not return usable data for this brief…". Raw satellite classes stay in a `<details>` so open-vocabulary labels (`runway`, `others`) remain inspectable for Sky Harbor, whose buckets are honestly 100% Other.

**Heat Zones** is now a client section (`HeatZonesSection`) reading the selected observation from context. The section head gains a teal-ruled context line naming the selected date and stating that zones and scores are independent per date. Chart, table, computed notes and "Show Heat Zones on the map" all follow the selected date.

**Method / provenance.** Callout, method text and band strip are bundle text and stay. The "What this bundle returned" block is computed for the primary Study Date and hidden when empty (real bundle: empty — full coverage, all Sites inside tiles, no uniform field, no empty zones). Zone tag counts are labelled as primary-date counts. Provenance table lists 13 rows in bundle order (snapshot/exceedance per date, then per-Site env and satellite, then the report) and the footer shows three credit lines: 85,820 in this bundle, 54,540 earlier release (legacy, pipeline archive, not used here), 140,360 total. The citations block and its heading are omitted entirely when `meta.citations` is empty.

**Role glyphs.** One shared source, `lib/glyphs.ts`, feeds both React badges (`PinBadge`) and the MapLibre HTML markers: airport = aeroplane path, capitol = lantern + dome + pediment + four columns + steps, amusement park = ferris wheel (ring, six spokes, hub, A-frame). All draw in `currentColor` inside the existing ink round pin; no thermal colours on pins. Map key simplifies to glyph + short Site name ("Sky Harbor Airport", "State Capitol", "Enchanted Island") because the role is what the glyph encodes.

**Map data updates (no remount).** `MapPlate` reads the selected observation from context. The map is still created once on mount from refs (`tilesRef`, `frameRef`, …). A dedicated effect on `[ready, tiles, frame]` calls `GeoJSONSource.setData()` on the `tiles` source (feature properties id/score/temp/exceed/zone_id/zone_label/band) and on the `aoi` coverage-outline source, updates `maxBounds`, and re-frames only if the coverage bounds key actually changed (all three delivered dates share one 5,135-tile grid, so the camera stays put). The existing paint effect on `[layer, ready, domains, zones]` re-applies `paintForLayer` with a 260 ms fill-colour transition (0 ms under reduced motion). A tile selected on one date is dropped when the tile id is absent from the next observation. This keeps the v1.0.1 layer fixes (outline from returned tile coverage, layer-specific uniform fills) intact for every date.

**Tile data table.** Now lazy and paged: rows render on first open and 200 per page with Previous/Next, "Showing tiles 1–200 of 5,135, hottest first" (`role="status"`) and "Page 1 of 26"; changing Study Date resets to page 1 and scrolls the region to top. The caption names the range and the table still gives every tile's centroid, Snapshot °C/°F, Exceedance, score, band and zone in hottest-first order.

### 10.3 Why the page embeds all three observations

The bundle is still read once at build time and nothing is fetched at runtime: all three observations travel in the page payload so a date switch is a synchronous React commit plus a MapLibre `setData` (measured 36 ms to two frames at 1440px, no long tasks). Trade-off: `index.html` is ~6.1 MB uncompressed (flight payload ~5.5 MB for 15,405 tiles); static hosts serve it compressed, and the same data is already offered as the JSON download. A runtime fetch of `/data/heat-brief-phx.json` was rejected because it would break the "nothing fetched in the browser" property and `HEAT_BRIEF_DATA_PATH` fixture builds.

### 10.4 `/brief` printable route (v2.0)

Page 1 — masthead (title, "Central Phoenix, Phoenix, Arizona", Primary Study Date, All Study Dates, Snapshot, threshold, AOI), "Key findings for the primary Study Date" (bundle-driven: heat range + hottest/coolest zone, Site apparent-temperature range, land-cover contrast; coverage/zone-collapse findings only appear when the data warrants them), "Heat Zones on 20 September 2025", "How the three Sites compare on 20 September 2025" with a new "Score on each Study Date" row (three stacked year lines per Site), the Heat Intelligence Report block and the page footer.

Page 2 — "Three Study Dates at a glance" (Study Date + short date + "(primary)", Tiles, Heat Severity Score range with bands present, Snapshot temperature range °C + °F, Exceedance range with "tile range"/"same on every tile", Heat Zones with tiles + "all populated"/"single heat class"/"N empty"; note that scores are independent per date), "Method, limitations and data caveats" (callout, 3-column method flow, 3-column Limitations and Data caveats), and "Provenance" with the 13 rows split 7/6 across two side-by-side tables, credits total 85,820 and a paragraph noting the earlier release's 54,540 and 140,360 total. Citations are omitted when empty; the h2 drops "and citations" accordingly. Site land-cover cells read "No satellite measurement" for a null `land_cover`, and the footnote's land-cover and Reference Point sentences are assembled from the data. Verified 2 Letter pages with `page.pdf`.

### 10.5 Critique pass — what changed after looking at real-data screenshots

1. **Zone bars were invisible.** With real values the chart showed empty tracks with a 2px tick: `.bar-fill` is a `<span>` inside a blockified `<span>` track, so `width`/`height` were ignored (an inherited v1 defect the uniform v1 data had hidden). Fixed with `display: block` on `.bar-fill`; bars now fill (90.4 / 68.6 / 39.2 / 24.7 on 2025).
2. **5,135-row tile table stalled the page.** The first implementation rendered every row on open: 865 ms to open, DOM 988 → 47,201 elements, and a date switch with the table open took ~800 ms. Replaced with lazy render + 200-row pages: open ~160 ms, DOM ~2.8k, Next page ~67 ms, date switch with table open ~119 ms. The text equivalent stays complete and honest because the range text and caption name the displayed rows.
3. **Airport land cover reads 100% Other.** Sky Harbor's segmentation returned only `runway` (21.69%) and `others` (78.31%), both outside the fixed buckets. The bar/legend show Other 100.0% with zero elsewhere, the raw-class list exposes `runway`/`others`, limitation 8 explains the counting rule, and the brief's land-cover finding now says "Sky Harbor Airport has every mapped satellite class in 'other'" instead of "0.0% impervious with 0.0% vegetation".
4. **Narrow temperature spreads on a full ramp.** Real Snapshot spreads are 0.34–0.90 °C; the ramp still spans each date's min–max (per the scoring design) and ticks show real °C/°F. Legend foot notes now say the ramp spans only that Study Date's tile range so a small numerical spread fills the full colours.
5. **Dead CSS removed.** All `.why-band`, `.why-grid`, `.why-item`, `.cite-ref*`, `.why-foot`, `.brief-why*`, `.zone-axis` and `.about-band` rules (including responsive references) were deleted rather than left unused.
6. **Stale copy swept.** Rendered page text (home + brief) contains none of: Central City South, Bethune, Henson, Buckeye, school, transit, Why this AOI, Reference Point (and the bundle contains none of the first six). Hero, ledes, metadata, footer, provenance, method notes and brief speak in AOI/Site/Study Date terms with values computed from the bundle. `shortSiteName` shortens the three long Site names for pins and keys only; full names stay in the ledger and brief.
7. **Nothing added for decoration.** No new shadows, gradients, cards or section numbers were introduced; the date strip reuses the existing control border, hard-offset shadow, ink/caliche/sheet palette and teal focus ring.

### 10.6 Verification log (v2.0, real bundle)

- `npm ci` in `web/` — clean install (59 packages). `npm run typecheck` — clean. `npm run build` (Next 16.5.3, Turbopack, static export) — passes; `/`, `/brief`, `/icon.svg` prerendered; `out/data/heat-brief-phx.json` 18.7 MB, `out/index.html` ~6.1 MB.
- Negative validation: building against the v1 bundle fails the build loudly (`[heat-brief] Invalid bundle at …: missing key "observations"` or the schema 2.x message), and a malformed `{ "meta": {} }` fails with `missing key "observations"`.
- Playwright (Chrome via `playwright-core`, static `serve-out.mjs` on :4173, 1440×1000) — 76/76 scripted checks passed:
  - Default state is 2025 primary (`aria-pressed` on the 2025 tab, status line, map key = 3 Sites, hero metadata).
  - Switching 2023 → 2024 → 2025 updates: pressed tab, status line, map region label, legend title/ticks, zone legend, zone chart aria-label, zone table rows, section context line, tile table summary. Canvas screenshots hash differently across all three dates on all four layers (severity, temperature, exceedance, Heat Zones) and across all four layers on every date; 4 of the 12 canvas captures were also inspected visually (2023 severity, 2025 temperature, 2025 zones, and the populated zone bars/legend in the zone section).
  - Tile table: lazy (200 rows), first 2023 row = tile 1924 (75.5, Extreme, Hot & Persistent); Next = tiles 201–400 (Page 2 of 26); date switch to 2025 keeps the table open, resets to page 1 with tile 84 first; scroller capped at 416px.
  - "Show Heat Zones on the map" switches to the zones layer and scrolls the plate to y≈81; Site pin click selects the column, scrolls it to y≈88 and focuses it; "Show on map" re-selects the pin and returns to the plate at y≈88.
  - Fresh load: first Tab lands on the visible skip link (top 10px); Tab reaches a date tab in 8 steps with a 3px solid teal `:focus-visible` ring; Enter on the 2024 tab selects it and updates the `role="status"` line.
  - Copy: zero occurrences of Central City South, Bethune, Henson, Buckeye, Why this AOI, school, transit, Reference Point in rendered text. Provenance = 13 rows with labels Snapshot/Exceedance heatmap × 3 dates, Environmental parameters × 3, Satellite land cover × 3, Heat Intelligence Report; footer totals 85,820 / 54,540 / 140,360; no citations heading; Heat Intelligence anchored at Tile 84, primary 2025-09-20.
  - Responsive: no horizontal overflow at 1440, 1280, 1024, 820, 390, 360 on `/`; date tabs stay inside the viewport at every width (360: tabs 34–326px, map 374px tall; 390: tabs 34–356px, map 406px). `/brief` no overflow at 1440 and 390. No console errors, page errors or failed requests at any width.
  - Reduced motion (`reducedMotion: 'reduce'`): layer and date switches still change the canvas with 0-duration transitions; no errors.
  - Performance (headless Chrome, 1440px, three runs): load → map ready ~1.4–1.8 s; date switch commit 32–37 ms to two frames, 0 long tasks; layer switch 12–15 ms; open paged tile table ~160–175 ms (DOM 988 → 2,793); Next page 67–130 ms; date switch with table open ~120–130 ms.
- `/brief/`: 2 Letter pages via `page.pdf({ format: 'Letter', printBackground: true, preferCSSPageSize: true })` (570,085 bytes), confirmed with pdfjs-dist (612×792 pt; page 2 starts at "Three Study Dates at a glance" and ends with the provenance totals + "Page 2 of 2"). PDF text contains the 3-year ranges (5,135 tiles each date; score 0.6–75.5 / 1.2–79.1 / 15.4–96.0), 13 provenance requests, 85,820 / 54,540 / 140,360, and no stale names. Mobile 390 screenshot stacks cleanly with in-sheet horizontal scrolling for wide tables.
- Desktop screenshots inspected visually: hero 1440 (real 2025 severity field + date strip), Sites ledger 1440 with real metrics, by-date tables and satellite panels, Heat Zones 1440 (filled bars + real table values), Heat Intelligence 1440, Method/provenance 1440, Brief page 1–2 at 1440, hero at 390 and 360, Sites and map key at 390, map layers (2023 severity, 2025 temperature, 2025 zones). Screenshots (temp, not committed): `C:\Users\vpp50\AppData\Local\Temp\heat-brief-v2-fixture\shots\` — `v2-1440-hero.png`, `v2-1440-sites.png`, `v2-1440-zones.png`, `v2-1440-hi.png`, `v2-1440-method.png`, `v2-1440-full.png`, `v2-1280-hero.png`, `v2-1024-hero.png`, `v2-820-hero.png`, `v2-360-hero.png`, `v2-360-hero-2023.png`, `v2-360-sites.png`, `v2-360-zones.png`, `v2-390-hero.png`, `v2-390-hero-2023.png`, `v2-390-sites.png`, `v2-390-zones.png`, `v2-map-<year>-<layer>.png` (12), `v2-brief-1440-full.png`, `v2-brief-390-full.png`, `v2-brief.pdf`. (`home-1440-*.png` in the same temp folder are from the earlier synthetic-fixture development pass and are not real-data evidence.)

### 10.7 Skills consulted

- `frontend-design` (local skill): kept the Midday survey plate system; the date strip reuses existing ink/caliche/sheet tokens, Big Shoulders numerals and hard offset shadows instead of introducing cards, gradients or numbered eyebrows; critique pass driven by screenshots (§10.5) with restraint (one new signature element, dead CSS removed).
- `find-skills` queries via `npx skills find`: "multi-series time selector accessible tabs" (no relevant skill matched); "WCAG tabs accessibility" → `vercel-labs/agent-skills@web-design-guidelines` (999.8K installs; used as a checklist reference for focus, live regions and touch targets); "maplibre geojson source update" → `maplibre/maplibre-agent-skills@maplibre-tile-sources` (1.5K installs, official MapLibre repo) and its related `maplibre-source-wiring`: adopted the guidance to keep the GeoJSON source instance and update it (`setData`) instead of recreating the map or layers. `promoteId`/feature-state was not needed because layer filtering uses feature properties. No skill was installed and no dependency added.

### 10.8 Remaining items / assumptions

- `web/public/downloads/heat-brief-phx.pdf` in this worktree is still the v1 export (567 KB, 16:17). The v2 PDF exported and verified here sits at `C:\Users\vpp50\AppData\Local\Temp\heat-brief-v2-fixture\shots\v2-brief.pdf`; the orchestrator should export `/brief/` after the final build and copy it to `web/public/downloads/heat-brief-phx.pdf` (frontend does not write `web/public/**`).
- Uniform-field and empty-zone / unmeasured-Site paths are not exercised by the delivered bundle (all dates vary, all zones populated, all three satellites succeeded, all Sites inside tiles). They remain implemented and were exercised earlier with a synthetic schema 2.0 fixture (7.77 MB, 5,376 tiles/date, one Site with `land_cover: null`, 2 satellite provenance rows) during development; the notes, uniform fills and "No satellite measurement" column rendered and the build warned about the 14,400-credit satellite gap.
- `meta.provenance` credits are summed and compared with `meta.credits_spent`; mismatches warn (not fail) to stay tolerant of partial satellite failures.
- Duplicate geometry across the three dates accounts for roughly two-thirds of the page payload; if initial HTML weight becomes a concern, a build-time "shared geometry" client payload is the next optimisation (not needed for correctness).
- The sticky-header overlap visible in some element screenshots is a Playwright element-capture artifact (the sticky header stays painted while the section is scrolled under it); page screenshots and scroll positions confirm real layout is unaffected.
