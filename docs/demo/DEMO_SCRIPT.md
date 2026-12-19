# Heat Brief PHX — 2:46 demo script

**Recording:** [`heat-brief-phx-demo.mp4`](./heat-brief-phx-demo.mp4) (1440×900, H.264, no audio, captions burned into the recording via a demo caption band and cursor halo).
**Site:** https://heat-brief-phx.vercel.app

The video is a screen-captured Playwright walkthrough of the live production site. Approximate scene timestamps and on-screen captions are below so the demo can be re-narrated live if desired.

| Approx. time | Scene | On-screen action | Caption / narration |
| --- | --- | --- | --- |
| 0:00–0:17 | Opening / hero | Loads live site, points at title cartouche and map plate | “Heat Brief PHX — a planner-facing heat decision brief for Central City South, Phoenix.” “Study Date 20 September 2025 · 14:00 MST snapshot · hours strictly above 35 °C · cached data, zero runtime API calls.” |
| 0:17–0:43 | Layer switcher (map toolbar) | Clicks **Snapshot temperature**, **Exceedance hours**, **Heat Zones**, then returns to **Heat Severity Score** | “Layer: Snapshot temperature. Every one of the 131 returned tiles reads 38.81 °C (101.86 °F).” “Layer: Exceedance hours. Every tile is above 35 °C for 11.0 hours on the Study Date.” “Layer: Heat Zones. KMeans collapses to one populated zone because the heat field is uniform.” “Layer: Heat Severity Score. All 131 tiles score 50.0 (High) — one coarse catalog reading covers the AOI.” |
| 0:43–0:54 | Tile readout | Moves pointer onto the map, clicks a tile; pinned readout appears; closes it | “A tile readout shows 38.81 °C (101.86 °F), 11.0 h above threshold, score 50.0 — uniform, not invented variation.” |
| 0:54–1:26 | How the three Sites compare | Clicks the Bethune Elementary pin (jumps to Sites), points at the Site headings, scrolls to the land-cover band, and points at the transit note | “How the three Sites compare: school, park and transit — aligned readings, °C first with °F secondary.” “Land cover differs: Bethune is 72.8% impervious / 5.2% vegetation; Henson Park is 42.5% / 47.4%.” “The transit Site has no paid satellite measurement — stated plainly rather than faked.” |
| 1:26–1:36 | Heat Zones | Scrolls to Heat Zones, shows the table and bar chart, points at “Show Heat Zones on the map” | “Heat Zones: one populated zone and three ‘No tiles’ rows — no imaginary microclimates.” |
| 1:36–1:47 | Why this AOI | Scrolls into the full-bleed dusk context band, points at a context heading | “Why this AOI: sourced context with caveats — ZIP 85007 injury deaths, SVI tracts, low canopy, new light rail.” |
| 1:47–1:56 | Heat Intelligence Report | Scrolls to the report section and PDF card | “Heat Intelligence Report: FortyGuard narrative context anchored at the highest-severity tile — never a scoring input.” |
| 1:56–2:22 | Methodology, limitations, provenance | Scrolls through Methodology, Limitations, and the provenance/credit ledger | “Methodology, limitations and provenance: exposure-only relative score, explicit caveats, and 54,540 credits across 8 requests.” “Limitations name the coarse uniform heat field, partial tile coverage, null satellite imagery dates, and coarse env grid.” “Provenance lists activity IDs, fetch times and the exact credit ledger — fully auditable.” |
| 2:22–2:46 | Downloads and printable brief | Scrolls to top, points at **Download brief (PDF)** and **Download data (JSON)**, opens `/brief/`, shows the 2-page brief | “Download the two-page PDF brief or the full machine-readable JSON bundle — both precomputed.” “The printable two-page brief is generated from the same cached bundle and ships as heat-brief-phx.pdf.” |

## One-paragraph pitch

Heat Brief PHX is a planner-facing heat decision brief for Central City South, Phoenix on Study Date 20 September 2025. It maps 131 returned 100 m tiles for a 14:00 MST snapshot and full-day hours above 35 °C, compares three Sites (school, park, transit) with environmental readings and satellite land-cover context, and labels KMeans Heat Zones. The API returned a uniform coarse-cell heat field, so the brief says so honestly instead of staging fake variation: every tile is 38.81 °C, 11.0 h above threshold, and scores 50.0 High in the relative Heat Severity Score. The site is a zero-runtime-API static export built from a cache-first pipeline; all eight paid activities (54,540 credits) are auditable in the bundle and docs.
