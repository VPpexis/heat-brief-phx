# Heat Brief PHX — Design Plan

Owner: frontend + design lead (web/)
Status: revised plan (v2) — approved for build. Review notes in §3 record what changed from the first draft and why.

## 1. Subject grounding

**What this is.** A one-page, static heat decision brief for planners and community heat advocates covering the 1.9 km² Central City South AOI in Phoenix on one Study Date (20 September 2025), 14:00 MST Snapshot, exceedance threshold above 35 °C.

**What world it lives in.** Not a SaaS analytics dashboard. It belongs to three real visual traditions:

1. **Thermal survey** — satellite heat maps, infrared readouts, a continuous ramp from pale straw through ember to dusk aubergine.
2. **Civic field sheet** — the printed map plate with a cartouche (title block), neatline, legend and key in the margin, prepared by a city heat office for a meeting.
3. **Phoenix street-grid signage** — Highway Gothic lettering on street signs, bus stops and the new B Line station; a city whose geography is read through its street grid.

**Primary job of the page.** Answer "where is the heat worst, and how do the three Sites compare?" in the first screen (map + cartouche), then let a planner verify the comparison (Sites), the grouping (Heat Zones), the human context (Why this AOI), the vendor narrative (Heat Intelligence Report) and the method (Methodology, limitations, provenance). A second route `/brief` gives a print-ready 1–2 page version for PDF export.

**Audience and tone.** Planners and advocates read on laptops and phones between meetings; FortyGuard reviewers read for rigor. Copy is plain, active, sentence case, specific. Glossary terms only (Heat Severity Score, Heat Zone, Snapshot, Exceedance, Study Date, AOI, Site, Reference Point, Heat Intelligence Report). No filler, no middle-dot metadata strings, no arrows on buttons.

## 2. Direction: "Midday survey plate"

The map is the hero. The opening screen is a single **field sheet**: a left **cartouche** (title, AOI, study metadata, framing, downloads) joined to a large **map plate** (layer switcher toolbar, interactive tile map, legend strip, map key) inside one ink-stroked sheet. Everything after it is quiet, ordered and data-dense, like the inside pages of a survey brief.

**The one bold element.** The thermal map plate — opaque tile fills in a single continuous "desert heat" ramp, a heavy ink AOI boundary, shape-coded pins and labels readable at every width, all framed like an instrument, not a widget. The visual risk is the combination of a cool chalk ground, aubergine ink, hard offset print shadows and tall condensed display numerals. No gradients-as-decoration, no glassmorphism, no floating cards.

**Second, deliberate contrast.** "Why this AOI" sits on a full-bleed dusk-aubergine band. It is the editorial, human context — visually unmistakably *not* scoring data — and it gives the long page one strong change of key.

**Shape tells you what kind of place; color tells you how hot.** Role shapes (school = square, park = circle, transit = diamond, reference point = hollow ring) are always ink-on-chalk, never thermal colors. Thermal colors are reserved for heat values on the map, legend, band chips and zone swatches. Land-cover colors are semantic (impervious slate, vegetation green, bare soil tan, water blue) and never overlap with heat semantics.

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

1. **Masthead + hero.** Slim top bar: wordmark and anchor nav (Map, Sites, Heat Zones, Why this AOI, Heat Intelligence Report, Method) + "Printable brief" link to `/brief/`. Cartouche: `h1` "Heat Brief PHX", AOI "Central City South, Phoenix, Arizona", framing sentence written from data (study date, area), four metadata rows (Study Date, Snapshot, Exceedance threshold, AOI area), two download buttons from `meta.links` + text link to `/brief/`. Map key lists the 3 Sites by shape + role + name and the Reference Point as context only.
2. **Tile map.** As above. Legend per layer: Severity (ramp, 0/25/50/75/100 ticks, four band names under their quarters, note "relative within this AOI and Study Date"); Snapshot temperature (ramp scaled to tile min/max, ticks with °C primary and °F stacked beneath; single flat colour + "38.81 °C (101.86 °F) on every tile" when uniform); Exceedance (ramp 0 → max, ticks in hours; same uniform treatment); Heat Zones (four swatches with labels and tile counts; zones without tiles are muted and read "No tiles", with a foot line explaining that one heat class covered the AOI). A calm info strip above the canvas states when all tiles returned the same heat reading.
3. **Sites comparison ("How the three Sites compare").** One ledger sheet, three columns in bundle order (school, park, transit), rows aligned by subgrid: role tag + shape, name, address, a data-driven "Outside tile coverage" note when the Site is not inside any returned tile (distance to its nearest tile centroid), "Show on map" button; then Apparent temperature (lead, big display numerals, °C first / °F second, caption "feels-like, combines heat and humidity"), Heat Severity Score (score, band chip, Heat Zone swatch + label), Snapshot temperature, Exceedance, Wet-bulb temperature, Relative humidity, US AQI, Clear-sky solar irradiance (GHI), Elevation, Anchor temperature used for the environmental request. Below, a **land-cover band**: school and park columns carry the square satellite thumbnail (hidden gracefully if the image fails), stacked horizontal bar of the five buckets with value list, raw class note in a `<details>`, and a factual image caption (when year and date are null: "Image year and capture date were not provided, so this image is not dated to the Study Date."; when a year is present: "Image year 2026. Capture date unavailable. Not a Study Date image."). Transit column states plainly that no satellite measurement was purchased for that Site. Reference Point sits as a quiet note beneath: "7th Ave & Buckeye Rd bus hub (…). Shown for context only; not a measured Site. It has no readings in this brief."
4. **Heat Zones.** Brief explanation of the labels (Hot/Cooler by centroid Snapshot temperature, Persistent/Brief by centroid Exceedance within each pair), a data-driven note when the field is uniform or zones are empty, horizontal bar chart of mean Heat Severity Score sorted descending (empty zones show "No tiles in this zone" instead of a bar), table with zone swatch, tiles, mean score, mean Snapshot temp (°C + °F), mean Exceedance, score range (empty zones show 0 tiles and "—" in muted rows), plus "Show Heat Zones on the map" button.
5. **Why this AOI.** Full-bleed dusk band; h2 in Sheet; intro line stating these facts frame the brief and are not scoring inputs; four items from `context.why_this_aoi` with marigold superscript citation links jumping to the numbered citation list in Method. Body text preserved verbatim including caveats.
6. **Heat Intelligence Report.** Light section, two columns: narrative note ("Narrative context only — never an input to the Heat Severity Score"), anchor facts computed from `heat_intelligence` + matching tile (tile ID, coordinates, Snapshot temperature °C + °F, analyses, anchor tile score/band/zone), optional generated summary as an attributed excerpt; right: report-cover panel with a thermal cover band taken from the anchor tile's ramp position, title, and "Download the Heat Intelligence Report (PDF)".
7. **Methodology, limitations and provenance.** Sub-blocks: Heat Severity Score definition + band strip; Heat Zones method; units; a callout stating scores are relative within AOI/Study Date and measure exposure only, not vulnerability or health risk; lists for `meta.limitations` and `methodology.data_caveats`; provenance table (input, activity ID in mono, credits, fetched timestamp) with credits spent from `meta.credits_spent`, study date and "Source: FortyGuard API, precomputed; this page makes no FortyGuard calls"; numbered full citation list.
8. **Footer.** Ink band: product name, one-line scope, download links, basemap credit, schema/methodology versions.

## 5. `/brief` printable route (final layout after print calibration)

Screen: the brief appears as Letter-size sheets on the caliche ground with a small toolbar ("Print or save as PDF", "Back to the full brief"). Print: `@page { size: Letter; margin: 0.5in 0.55in }` gives a 7.4in × 10in content box per page; ink on white, all colors exact (`print-color-adjust: exact`), chrome hidden. The screen preview uses the same type sizes as print (WYSIWYG). On phone screens the multi-column blocks stack and wide tables scroll inside the sheet. Verified with `page.pdf({ format: 'Letter', printBackground: true })` at exactly **2 pages**.

- **Page 1 (data):** masthead (title, AOI, Study Date / Snapshot / threshold / AOI), "Key findings" computed from the bundle (uniform heat reading, Site comfort readings, tile coverage + Site outside coverage, land-cover contrast), Heat Zones table with inline mean-score bars, Site readings table (all metrics single-line with °F in parentheses, Heat Zone swatch + label, land-cover percentages in fixed order, transit "Not purchased"), footnote on anchors / coverage / land-cover dating / Reference Point, and a compact "Heat Intelligence Report" block (narrative-only statement, anchor tile/coords/temperature/analyses, generated summary).
- **Page 2 (context + method):** Why this AOI with citation numbers; a one-line callout that the score is relative and exposure-only; method text (Heat Severity Score, bands line, Heat Zones, Units) in a 3-column flow; Limitations and Data caveats in 3-column lists; Provenance with two side-by-side request tables (request, activity ID, credits; total credits spent) and a one-line fetch window; Citations in three columns; footer.
- No WebGL map in the PDF; zones and bands are carried by swatch + label, and the sheet stays legible in grayscale because every color is paired with text.

## 6. Build and verification plan

- Next.js App Router static export (`output: 'export'`, `trailingSlash: true`, `images.unoptimized`), Vercel Root Directory `web`, no runtime FortyGuard calls, no secrets. Fonts self-hosted via Fontsource (no build-time network fetch).
- Bundle read at build time from `web/public/data/heat-brief-phx.json`; `HEAT_BRIEF_DATA_PATH` allows a dev fixture outside the repo while the pipeline is still running. A schema sanity check fails the build loudly if the file is missing or malformed.
- Verify: `npm run build` → `web/out/index.html`, `web/out/brief/index.html`, data/download links; static server + Playwright screenshots at 1440, 1024, 390 and 360 px; keyboard pass; console/network error check; basemap-failure fallback check; print-to-PDF of `/brief` with `page.pdf({ format: 'Letter', printBackground: true })` and a page-count check (target 2 pages); contrast script over the token pairs.

## 7. Assumptions carried into the build (resolved against the real bundle)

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

- `npm run build` (Next 16.5.3, Turbopack, static export) — passes; writes `web/out/index.html`, `web/out/brief/index.html`, `out/data/**`, `out/downloads/fortyguard-heat-intelligence-report.pdf`, `out/maplibre/maplibre-gl-worker.mjs`.
- `npm run typecheck` (`tsc --noEmit`) — clean.
- Playwright (Chrome channel) against the exported site served by `scripts/serve-out.mjs`: hero, layers, tile hover + pinned readout, Escape, pin → site scroll/focus, `Show on map`, `Show Heat Zones on the map`, tile table, basemap-blocked fallback, reduced-motion — all behave; no console errors (only expected `ERR_ABORTED` for out-of-view tiles during camera moves).
- Responsive widths checked: 1440, 1200, 820, 390, 360; no horizontal overflow at any width on `/` or `/brief/`.
- `/brief/` PDF via `page.pdf({ format: 'Letter', printBackground: true })` — 2 pages, text within margins; verified page count and first/last text positions with pdfjs.
- Fonts self-hosted via Fontsource (`Big Shoulders Display Variable`, `Overpass Variable`, `Overpass Mono Variable`) — all report loaded; no build-time font fetch.
- Known outstanding item: `/downloads/heat-brief-phx.pdf` (subject of the "Download brief (PDF)" button) is not yet in `web/public/downloads/` — it is produced by exporting `/brief/` with Playwright and copying the result there; until then that one link returns 404.
