# Heat Brief PHX — Data Contract

This is the interface between the data pipeline (`pipeline/`) and the static frontend (`web/`).
Both sides must conform to this document. The pipeline writes the final public bundle to:

- `data/derived/heat-brief-phx.json` (canonical committed copy)
- `web/public/data/heat-brief-phx.json` (exact copy served by the frontend)

## Bundle shape

```jsonc
{
  "meta": {
    "product": "Heat Brief PHX",
    "schema_version": "1.0",
    "generated_at": "2026-12-19T00:00:00Z",          // ISO-8601 UTC
    "methodology_version": "1.0",
    "study_date": "2025-09-20",
    "timezone": "America/Phoenix",
    "timezone_label": "MST (UTC−7)",
    "snapshot_time_local": "14:00",
    "exceedance_threshold_c": 35,
    "exceedance_direction": "above",
    "credits_spent": 54540,
    "aoi": {
      "id": "central-city-south",
      "name": "Central City South",
      "place": "Phoenix, Arizona",
      "description": "Short factual description of the AOI.",
      "bounds": { "west": -112.0925, "east": -112.0728, "south": 33.4320, "north": 33.4415 },
      "center": { "lat": 33.4368, "lon": -112.0827 },
      "approximate_area_km2": 1.93,
      "polygon": {
        "type": "Polygon",
        "coordinates": [[[-112.0925, 33.4320], [-112.0728, 33.4320], [-112.0728, 33.4415], [-112.0925, 33.4415], [-112.0925, 33.4320]]]
      }
    },
    "links": {
      "json_brief": "/data/heat-brief-phx.json",
      "pdf_brief": "/downloads/heat-brief-phx.pdf",
      "heat_intelligence_report": "/downloads/fortyguard-heat-intelligence-report.pdf"
    },
    "provenance": {
      "heatmap_snapshot": { "activity_id": "…", "credits": 4220, "fetched_at": "…" },
      "heatmap_exceedance": { "activity_id": "…", "credits": 4220, "fetched_at": "…" },
      "env_params": [
        { "site_id": "bethune-elementary", "activity_id": "…", "credits": 2900, "fetched_at": "…" }
      ],
      "satellite": [
        { "site_id": "bethune-elementary", "activity_id": "…", "credits": 14400, "fetched_at": "…" }
      ],
      "heat_intelligence": { "activity_id": "…", "credits": 8600, "fetched_at": "…" }
    },
    "citations": [
      { "id": "shade-phoenix-2025", "label": "City of Phoenix, Shade Phoenix Plan (2025)", "url": "https://…" }
    ],
    "limitations": ["Plain-language limitation string.", "…"]
  },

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
  ],

  "sites": [
    {
      "id": "bethune-elementary",
      "name": "Bethune Elementary",
      "role": "school",
      "role_label": "School",
      "address": "1310 S 15th Ave, Phoenix, AZ 85007",
      "coordinates": { "lat": 33.4354, "lon": -112.0913 },
      "tile_id": "…",
      "severity_score": 57.3,
      "severity_band": "High",
      "zone_id": 1,
      "zone_label": "Hot & Brief",
      "snapshot_temp_c": 38.5,
      "exceedance_hours": 8.25,
      "env": {
        "anchor_temperature_c": 38.5,
        "apparent_temperature_c": 39.7,
        "wet_bulb_temperature_c": 22.7,
        "relative_humidity_percent": 24.9,
        "air_quality_idx": 54.5,
        "solar_irradiance_ghi_w_m2": 771.64,
        "elevation_m": 333.0,
        "timezone": "GMT-7"
      },
      "land_cover": {
        "image_url": "/data/satellite/bethune-elementary.png",
        "image_year": 2026,
        "image_date": null,
        "segments": { "building": 34.2, "tree": 8.1 },
        "buckets": {
          "impervious_pct": 55.0,
          "vegetation_pct": 12.0,
          "bare_pct": 20.0,
          "water_pct": 0.0,
          "other_pct": 13.0
        }
      }
    }
  ],

  "reference_points": [
    {
      "id": "7th-ave-buckeye-hub",
      "name": "7th Ave & Buckeye Rd bus hub",
      "coordinates": { "lat": 33.4370, "lon": -112.0826 },
      "note": "Shown for context only; not a measured Site."
    }
  ],

  "heat_intelligence": {
    "title": "FortyGuard Heat Intelligence Report",
    "anchor_tile_id": "…",
    "anchor_coordinates": { "lat": 33.44, "lon": -112.08 },
    "anchor_snapshot_temp_f": 101.8,
    "analyses": ["environmental", "urban"],
    "pdf_url": "/downloads/fortyguard-heat-intelligence-report.pdf",
    "summary": "Optional short factual excerpt/summary of the generated report."
  },

  "context": {
    "why_this_aoi": [
      { "title": "Short label", "body": "Fact with caveat.", "citation_ids": ["mcdph-2025-heat-deaths"] }
    ]
  },

  "methodology": {
    "score": "One-paragraph definition of Heat Severity Score and relative caveat.",
    "bands": [
      { "label": "Low", "min": 0, "max": 25 },
      { "label": "Moderate", "min": 25, "max": 50 },
      { "label": "High", "min": 50, "max": 75 },
      { "label": "Extreme", "min": 75, "max": 100 }
    ],
    "zones": "One-paragraph description of KMeans k=4 on standardized Snapshot temperature and Exceedance, and centroid-based labels.",
    "units": "Raw values are stored as returned by the API (°C); the interface displays °C first with °F secondary.",
    "data_caveats": ["Plain-language caveat.", "…"]
  }
}
```

## Fixed domain rules

- Final bundle keys and types must match the above; `land_cover` is `null` for the transit site (no satellite fetch).
- `sites` order: school, park, transit. Site ids:
  - `bethune-elementary` — Bethune Elementary, 1310 S 15th Ave, Phoenix, AZ 85007, role `school`, 33.4354, -112.0913
  - `matthew-henson-park` — Matthew Henson Park / Vernell Coleman Recreation Center, 803–830 W Tonto St, Phoenix, AZ 85007, role `park`, 33.4394, -112.0843
  - `buckeye-central-station` — Buckeye/Central Ave station (B Line), Central Ave & Buckeye Rd, Phoenix, AZ 85007, role `transit`, 33.4363, -112.0737
- Reference point: 7th Ave & Buckeye Rd bus hub, 33.4370, -112.0826.
- AOI: bounds W -112.0925, E -112.0728, S 33.4320, N 33.4415; center 33.4368, -112.0827.
- Study Date 2025-09-20 Phoenix local (MST, UTC−7). Snapshot = heatmap `analytic_type: tcm`, `filter_type: 1`, `start_time: 14:00`, `granularity: 100`. Exceedance = `analytic_type: exceedance`, `threshold: 35`, `direction: above`, `filter_type: 3`, `granularity: 100` (hours strictly > 35 °C over 00:00–23:59).
- Heat Severity Score: equal-weight mean of average-rank percentile ranks (0–100) of `snapshot_temp_c` and `exceedance_hours` across AOI tiles; bands Low <25, Moderate 25–<50, High 50–<75, Extreme ≥75. Round scores to 1 decimal.
- Heat Zones: KMeans k=4 on standardized two tile features. Labels determined from cluster centroids: rank clusters by centroid Snapshot temperature (top two = Hot, bottom two = Cooler); within each pair, higher centroid Exceedance = Persistent, lower = Brief → `Hot & Persistent`, `Hot & Brief`, `Cooler & Persistent`, `Cooler & Brief`.
- Zone summary: mean member-tile severity score, mean snapshot temp, mean exceedance hours, tile count, min/max severity.
- Site severity/zone/tile fields come from the tile containing the site point (fallback nearest tile centroid).
- Env params: each site request uses the containing tile's snapshot temperature (raw °C) as the required `temperature` anchor; read the 14:00 local entry from the response arrays. Display apparent temperature, wet-bulb, RH, AQI, GHI, elevation.
- Land cover buckets: vegetation = `tree`, `plant`, `grass`; impervious = `building`, `road, route`, `sidewalk, pavement`, `car`, `truck`, `fence`; bare = `earth, ground`; water = `sea`; other = `others` plus unknown labels.
- Context block content (hardcoded in pipeline metadata, with citations from `meta.citations`):
  - **ZIP 85007 heat deaths**: Maricopa County MCDPH 2025 report lists 85007 with 26 heat-related deaths by injury ZIP (largest count in its ZIP table). Must be labeled as a place-of-injury ZIP count that includes downtown-west/Capitol and unhoused residents, not a neighborhood death rate.
  - **Tract vulnerability**: core tracts 1143.02 and 1148 have CDC/ATSDR SVI 0.936 and 0.974; 42–49% of residents have 3+ heat-vulnerability factors (ACS 2020–24 / SVI 2022 / ADHS AZSVI; different vintages).
  - **Canopy**: City of Phoenix Shade Phoenix Plan (2025) finds tree canopy lowest in Central City South / West Phoenix / I-17 corridor, often under 8%, sometimes under 5% (Central City village average 5.7%).
  - **Transit investment**: Buckeye/Central Ave B Line station opened June 7, 2025 (Valley Metro); City TOD planning through Dec 2026; frames school ↔ park ↔ transit "last mile" shade story.
- Approved budget: exactly 54,540 credits = 2 heatmaps (4,220 × 2) + 3 env_params (2,900 × 3) + 2 satellites (14,400 × 2) + 1 Heat Intelligence report (8,600). No other paid calls.

## Security

- The API key is never stored in the repo, bundle, raw cache, logs, or frontend. Pipeline reads `FORTYGUARD_API_KEY` from env, or from a local file path passed via `FORTYGUARD_API_KEY_FILE`.
