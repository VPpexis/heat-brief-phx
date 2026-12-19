# Heat Brief PHX — Data Contract (schema v2.0)

Interface between the data pipeline (`pipeline/`) and the static frontend (`web/`). The pipeline writes the public bundle to:

- `data/derived/heat-brief-phx.json` (canonical committed copy)
- `web/public/data/heat-brief-phx.json` (exact copy served by the frontend)

Schema v2.0 adds **three Study Dates** (2023, 2024, 2025), a larger **Central Phoenix AOI**, and **three new Sites**. Legacy Central City South raw responses stay in `data/raw/` for audit; they are no longer referenced by the bundle or frontend.

## Bundle shape

```jsonc
{
  "meta": {
    "product": "Heat Brief PHX",
    "schema_version": "2.0",
    "generated_at": "2026-12-19T00:00:00Z",          // ISO-8601 UTC
    "methodology_version": "2.0",
    "study_date": "2025-09-20",                        // primary / latest Study Date
    "available_dates": ["2023-09-20", "2024-09-20", "2025-09-20"],
    "timezone": "America/Phoenix",
    "timezone_label": "MST (UTC−7)",
    "snapshot_time_local": "14:00",
    "exceedance_threshold_c": 35,
    "exceedance_direction": "above",
    "credits_spent": 85820,                            // new requests in this bundle
    "prior_credits_spent": 54540,                      // legacy v1 bundle (kept in data/raw only)
    "total_credits_spent": 140360,
    "aoi": {
      "id": "central-phoenix-airport-capitol-encanto",
      "name": "Central Phoenix",
      "place": "Arizona",
      "description": "A ~53 km² study area spanning Phoenix Sky Harbor International Airport, the Arizona State Capitol, and Enchanted Island Amusement Park at Encanto Park.",
      "bounds": { "west": -112.1032, "east": -112.0008, "south": 33.42885, "north": 33.47899 },
      "center": { "lat": 33.45392, "lon": -112.052 },
      "approximate_area_km2": 52.9,
      "polygon": {
        "type": "Polygon",
        "coordinates": [[
          [-112.1032, 33.42885], [-112.0008, 33.42885], [-112.0008, 33.47899], [-112.1032, 33.47899], [-112.1032, 33.42885]
        ]]
      }
    },
    "links": {
      "json_brief": "/data/heat-brief-phx.json",
      "pdf_brief": "/downloads/heat-brief-phx.pdf",
      "heat_intelligence_report": "/downloads/fortyguard-heat-intelligence-report.pdf"
    },
    "provenance": {
      "heatmaps": [
        {
          "study_date": "2023-09-20",
          "snapshot": { "activity_id": "…", "credits": 4220, "fetched_at": "…" },
          "exceedance": { "activity_id": "…", "credits": 4220, "fetched_at": "…" }
        }
        // one entry per Study Date, ascending
      ],
      "env_params": [
        { "site_id": "phoenix-sky-harbor-airport", "activity_id": "…", "credits": 2900, "fetched_at": "…" }
        // three sites
      ],
      "satellite": [
        { "site_id": "phoenix-sky-harbor-airport", "activity_id": "…", "credits": 14400, "fetched_at": "…" }
        // only sites with a completed satellite response
      ],
      "heat_intelligence": { "activity_id": "…", "credits": 8600, "fetched_at": "…" }
    },
    "citations": [],                                    // may be empty; UI hides citations block when empty
    "limitations": ["Plain-language limitation string.", "…"]
  },

  "observations": [
    {
      "study_date": "2023-09-20",
      "label": "2023",
      "tiles": [
        {
          "id": "tile_id from heatmap",
          "centroid": { "lat": 33.44, "lon": -112.08 },
          "geometry": { "type": "Polygon", "coordinates": [[[lon, lat], "…"]] },
          "snapshot_temp_c": 38.77,
          "exceedance_hours": 8.25,
          "severity_score": 57.3,
          "severity_band": "High",
          "zone_id": 1,
          "zone_label": "Hot & Brief"
        }
      ],
      "zones": [
        {
          "id": 0,
          "label": "Hot & Persistent",
          "tile_count": 50,
          "mean_severity_score": 71.2,
          "mean_snapshot_temp_c": 38.4,
          "mean_exceedance_hours": 10.2,
          "min_severity_score": 55.0,
          "max_severity_score": 99.0
        }
      ]
    }
    // ascending order: 2023-09-20, 2024-09-20, 2025-09-20
  ],

  // Primary (latest, 2025-09-20) mirrors for convenience; must be byte/value identical to observations[2]
  "tiles": [ /* same shape */ ],
  "zones": [ /* same shape */ ],

  "sites": [
    {
      "id": "phoenix-sky-harbor-airport",
      "name": "Phoenix Sky Harbor International Airport",
      "role": "airport",
      "role_label": "Airport",
      "address": "3400 E Sky Harbor Blvd, Phoenix, AZ 85034",
      "coordinates": { "lat": 33.43285, "lon": -112.00679 },
      "tile_id": "…",
      "severity_score": 50.0,
      "severity_band": "High",
      "zone_id": 0,
      "zone_label": "Hot & Persistent",
      "snapshot_temp_c": 41.2,
      "exceedance_hours": 11.0,
      "env": {
        "anchor_temperature_c": 41.2,
        "apparent_temperature_c": 42.3,
        "wet_bulb_temperature_c": 23.4,
        "relative_humidity_percent": 24.1,
        "air_quality_idx": 54.5,
        "solar_irradiance_ghi_w_m2": 771.64,
        "elevation_m": 335.0,
        "timezone": "GMT-7"
      },
      "land_cover": {
        "image_url": "/data/satellite/phoenix-sky-harbor-airport.png",
        "image_year": null,
        "image_date": null,
        "segments": { "building": 90.2, "road, route": 5.1 },
        "buckets": {
          "impervious_pct": 95.3,
          "vegetation_pct": 0.5,
          "bare_pct": 2.0,
          "water_pct": 0.0,
          "other_pct": 2.2
        }
      },                                                // null if satellite failed/not available
      "by_date": {
        "2023-09-20": { "tile_id": "…", "snapshot_temp_c": 39.1, "exceedance_hours": 9.0, "severity_score": 61.0, "severity_band": "High", "zone_id": 1, "zone_label": "Hot & Brief" },
        "2024-09-20": { "…": "same shape" },
        "2025-09-20": { "…": "same shape; identical to top-level site tile fields" }
      }
    }
    // order: airport, capitol, amusement park
  ],

  "reference_points": [],                               // empty in v2.0

  "heat_intelligence": {
    "title": "FortyGuard Heat Intelligence Report",
    "anchor_tile_id": "…",                              // highest-severity tile of primary 2025-09-20 observation
    "anchor_coordinates": { "lat": 33.44, "lon": -112.08 },
    "anchor_snapshot_temp_f": 101.8,
    "analyses": ["environmental", "urban"],
    "pdf_url": "/downloads/fortyguard-heat-intelligence-report.pdf",
    "summary": "Optional short factual summary or metadata line."
  },

  "methodology": {
    "score": "One-paragraph definition of Heat Severity Score; computed independently per Study Date and relative within this AOI and that date; exposure only.",
    "bands": [
      { "label": "Low", "min": 0, "max": 25 },
      { "label": "Moderate", "min": 25, "max": 50 },
      { "label": "High", "min": 50, "max": 75 },
      { "label": "Extreme", "min": 75, "max": 100 }
    ],
    "zones": "One-paragraph description of KMeans k=4 on standardized Snapshot temperature and Exceedance per Study Date, centroid-based labels, uniform-field collapse handling.",
    "units": "Raw values are stored as returned by the API (°C); the interface displays °C first with °F secondary.",
    "data_caveats": ["Plain-language caveat.", "…"]
  }
}
```

`context` and `why_this_aoi` are removed in v2.0 (the Why this AOI section was removed by request).

## Fixed domain rules — v2.0

- **AOI:** bounds W `-112.1032`, E `-112.0008`, S `33.42885`, N `33.47899`; center `33.45392, -112.052`; ~52.9 km². Name `Central Phoenix`, place `Arizona` (displayed as "Central Phoenix, Arizona").
- **Sites** (order airport, capitol, amusement park):
  - `phoenix-sky-harbor-airport` — **Phoenix Sky Harbor International Airport**, role `airport`, role_label `Airport`, address `3400 E Sky Harbor Blvd, Phoenix, AZ 85034`, `33.43285, -112.00679`
  - `arizona-state-capitol` — **Arizona State Capitol**, role `capitol`, role_label `Capitol`, address `1700 W Washington St, Phoenix, AZ 85007`, `33.44812, -112.09721`
  - `enchanted-island` — **Enchanted Island Amusement Park**, role `amusement_park`, role_label `Amusement park`, address `1202 W Encanto Blvd, Phoenix, AZ 85007`, `33.47499, -112.08788`
- **Reference points:** `[]`.
- **Study Dates:** `2023-09-20`, `2024-09-20`, `2025-09-20`; primary/latest is `2025-09-20`. All times Phoenix local (MST, UTC−7).
- **Heatmaps per Study Date** (100 m granularity, AOI polygon as FeatureCollection):
  - Snapshot: `analytic_type: tcm`, `filter_type: 1`, `start_time: 14:00`.
  - Exceedance: `analytic_type: exceedance`, `filter_type: 3`, `threshold: 35`, `direction: above` (hours strictly > 35 °C over 00:00–23:59).
  - Each date is scored independently: Heat Severity Score = equal-weight mean of average-rank percentile ranks (0–100) of `snapshot_temp_c` and `exceedance_hours` within that date's tiles; bands Low <25, Moderate 25–<50, High 50–<75, Extreme ≥75; scores rounded 1 decimal.
  - Heat Zones per date: StandardScaler + KMeans(k=4, random_state=42, n_init=10) on the two tile features; label clusters deterministically from raw centroid means (rank by centroid Snapshot temp: top two Hot, bottom two Cooler; within each pair higher centroid Exceedance = Persistent, lower = Brief) → ids 0..3 in order [Hot & Persistent, Hot & Brief, Cooler & Persistent, Cooler & Brief]. Handle degenerate/uniform return honestly (may collapse to one populated zone; zones 4 entries with zero-tile nulls allowed).
- **Sites / env_params:** env_params requests are on the primary Study Date `2025-09-20` at 14:00, one per site, anchored to `snapshot_temp_c` of the tile containing that site in the 2025 observation (nearest tile centroid fallback). Read the 14:00 local array entry; elevation from location root; fields per contract. Top-level site tile fields come from the 2025 observation; `by_date` repeats tile metrics for all three dates.
- **Satellite:** one request per site (3 sites; granularity 100, `filter_type: 3`, start_date `2025-09-20`): airport, capitol, enchanted-island. If a satellite request fails or returns unusable/empty data, set that site's `land_cover: null` and keep going; do NOT make extra paid calls (max new spend 85,820 hard; user cap 100,000; an extra satellite would exceed 100,000). Save original images to `web/public/data/satellite/<site_id>.<ext>` (URL `/data/satellite/<site_id>.<ext>`); bucket classes: vegetation = tree/plant/grass; impervious = building/road, route/sidewalk, pavement/car/truck/fence; bare = earth, ground; water = sea; other = others + unknown. Remove legacy satellite PNGs (`bethune-elementary.png`, `matthew-henson-park.png`) from `web/public/data/satellite/` after new assets are created (legacy raw remains in data/raw).
- **Heat Intelligence Report:** anchored at highest-Heat-Severity-Score tile of the primary `2025-09-20` observation (tie-break lowest tile id), centroid lat/lon, `temperature` = that tile's snapshot °C converted to °F rounded 1 decimal (empirically API expects °F), `date: "2025-09-20"`, `analysis: ["environmental", "urban"]`. Download PDF immediately to `data/raw/heat_intelligence/<hash>.pdf` and copy to `web/public/downloads/fortyguard-heat-intelligence-report.pdf`.
- **New spend ledger (must total exactly 85,820; cap 100,000):**
  - 6 heatmaps (3 dates × snapshot+exceedance) × 4,220 = 25,320
  - 3 env_params × 2,900 = 8,700
  - 3 satellites × 14,400 = 43,200
  - 1 Heat Intelligence report × 8,600 = 8,600
  - Total = **85,820**.
  - Cache-first: canonical SHA-256 request keys; existing legacy cache entries untouched; new responses cached in `data/raw/`; rerun must make zero paid calls. Stop/guardrail on failure rather than exceeding 85,820 new credits. Any ambiguous/timeout POST must not be blindly retried. Do not re-fetch anything already cached.
- **Limitations/methodology copy:** update for new AOI, three dates, new site roles, multi-year non-comparability across dates (scores are relative within each date), coarse env grid/fixed anchor, heat index excluded, satellite model-estimated open vocabulary + null dates, point sites, no legacy Central City South/Bethune/Henson/transit references. `citations: []`; no `context`.
- **Security:** API key never stored in repo/bundle/cache/logs/frontend; pipeline reads `FORTYGUARD_API_KEY` or `FORTYGUARD_API_KEY_FILE`.
