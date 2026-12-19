# Heat Brief PHX — data pipeline (schema v2.0)

Cache-first Python pipeline that turns FortyGuard API responses into the static
bundle consumed by the frontend. See `docs/data-contract.md` for the bundle
contract (schema v2.0) and `docs/adr/0001-cache-first-static-architecture.md`
for the design rationale.

```
pipeline/
  run.py          single entrypoint: fetch (cache-first) -> derive -> export -> verify
  fortyguard.py   API client, canonical request keys, raw cache, report download
  derive.py       per-date Heat Severity Score, bands, Heat Zones, site attribution, v2.0 bundle, validation
  spec.py         fixed domain constants (AOI, Study Dates, Sites, budget, methodology copy)
  test_derive.py  unit tests for the derivation rules, v2.0 bundle/validation and cache keying
  requirements.txt
```

## Run

From the repo root (PowerShell, Git Bash, or any shell):

```bash
# API key from env (never committed):
export FORTYGUARD_API_KEY="..."           # or set FORTYGUARD_API_KEY_FILE=/path/to/key.txt
python pipeline/run.py

# Key in a local file outside the repo:
python pipeline/run.py --api-key-file "C:\path\to\fortyguard-api-key.txt"

# Never call the API (cache only; fails on a cache miss):
python pipeline/run.py --offline
```

- Python 3.11+ (developed on 3.14). Dependencies: `pip install -r pipeline/requirements.txt` (`numpy`, `scikit-learn`). Everything else is stdlib (`urllib.request`, `json`, `hashlib`).
- The key is read only from `FORTYGUARD_API_KEY`, `--api-key-file`, or `FORTYGUARD_API_KEY_FILE`. It is never written to disk, logs, raw cache, or the bundle.
- **Rerunning makes zero paid calls**: every request is keyed by the SHA-256 of the canonical JSON of `{"endpoint", "body"}`; a completed response in `data/raw/` is reused. With a warm cache the pipeline runs without any network access (and without a key); `Pipeline(max_new_credits=85820)` is a hard guard that refuses any paid submission that would exceed the approved new spend.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Full success; bundle exported and validated (satellite failures are reported in the bundle/summary and do not fail the run). |
| 2 | Guardrail stop: a required heatmap/env_params call failed (or offline cache miss). Nothing further was spent; cached responses are kept. |
| 3 | Bundle exported but the Heat Intelligence report failed (bundle has `heat_intelligence: null`; provenance credits reflect actual spend). |
| 4 | Bundle validation failed (see logged `VALIDATION:` lines). |
| 5 | Unexpected pipeline error (for example an ambiguous POST outcome). |

## Approved budget — exactly 85,820 new credits

| Product | Requests | Unit | Credits |
| --- | --- | ---: | ---: |
| Heatmaps: 3 Study Dates × (Snapshot `tcm` + Exceedance `> 35 °C`) | 6 | 4,220 | 25,320 |
| `env_params` (one per Site, primary 2025-09-20 14:00, anchor = containing 2025 tile's Snapshot °C) | 3 | 2,900 | 8,700 |
| `satellite` (one per Site, 2025-09-20, `filter_type: 3`, granularity 100) | 3 | 14,400 | 43,200 |
| `heat_intelligence` (anchor = highest-score tile of primary 2025-09-20, temperature in °F) | 1 | 8,600 | 8,600 |
| **New total** | **13** | | **85,820** |
| Prior v1 spend (legacy bundle, kept in `data/raw` only) | 8 | | 54,540 |
| **Cumulative total** | **21** | | **140,360** |

Order and guardrails:

1. For each Study Date ascending (`2023-09-20`, `2024-09-20`, `2025-09-20`): Snapshot then Exceedance; each date is parsed and derived before the next paid call. Any heatmap failure or data anomaly stops the run before any further paid call (HTTP 400 is free and env_params has a one-time fallback with an explicit `analysis` list).
2. `env_params` × 3 Sites on the primary date (anchor = 2025 containing tile's `snapshot_temp_c`). Any failure stops before satellite/report calls.
3. `satellite` × 3 Sites. If one Site fails or returns unusable data, that Site gets `land_cover: null`, the failure is recorded in `meta.limitations` and `summary.json`, and the remaining planned Sites continue. No extra paid calls are ever made.
4. `heat_intelligence` last (10-minute poll default). If it fails, the bundle is exported without it (exit 3); earlier cached calls stay reusable.
5. Export, validate, print summary.

## Cache layout (`data/raw/`)

```
data/raw/heatmap_snapshot/<sha256>.json           completed heatmap records (one per Study Date)
data/raw/heatmap_exceedance/<sha256>.json         completed heatmap records (one per Study Date)
data/raw/env_params_<site_id>/<sha256>.json       one per Site
data/raw/satellite_<site_id>/<sha256>.json        one per Site
data/raw/heat_intelligence/<sha256>.json          completed report status (signed URL redacted)
data/raw/heat_intelligence/<sha256>.pdf           downloaded Heat Intelligence report
data/raw/<product>/<sha256>.pending.json          transient: submitted activity awaiting completion (resume polling)
data/raw/<product>/<sha256>.failed.json           terminal Failed payload, kept for audit
data/raw/heat_intelligence/<sha256>.pending_download.json   transient: link held only while the PDF downloads
```

A completed record contains `request_key`, `product`, `endpoint`, `request_body`,
`activity_id`, `status`, `submitted_at`, `fetched_at`, `credits`, and the raw
completed `response` (never request headers or the API key).

Legacy v1 responses (Central City South AOI, 2025-09-20 only) remain untouched
in `data/raw/` for audit; their request keys differ from the v2.0 AOI/dates/Sites,
so they are never reused or overwritten.

Resilience rules:

- **Pending activity**: if the process dies while polling, the `.pending.json` marker lets the next run resume polling the same activity instead of submitting (and paying for) a new one.
- **Ambiguous POST**: transport errors or HTTP 5xx on POST are *not* retried automatically (`AmbiguousSubmitError`); check the API dashboard before rerunning.
- **Failed task**: the failed payload is saved as `.failed.json` and the pending marker is removed. Failed tasks are free per the API docs; a heatmap/env_params failure stops the pipeline (guardrail), while a satellite failure is handled per Site as above.
- **Heat Intelligence link**: the completed result's `download_link` is a temporary signed URL. It is never logged and never stored in the committed raw JSON (redacted to `<redacted:signed-url>`). The PDF is downloaded immediately; if that download is interrupted, the transient `pending_download.json` marker lets a rerun retry the download without a new paid call, and the marker is deleted once the PDF is saved.
- **Do not delete a cached record to "refresh"** unless you intend to spend its credits again. Delete `data/raw/<product>/<sha256>.json` only deliberately.

## Outputs

| File | Notes |
| --- | --- |
| `data/derived/heat-brief-phx.json` | Canonical schema v2.0 bundle (validated against the contract). |
| `web/public/data/heat-brief-phx.json` | Byte-identical copy served by the frontend. |
| `web/public/data/satellite/<site_id>.png\|jpg` | Satellite original image per Site (all 3 Sites; re-extracted from the raw cache on every run). |
| `web/public/downloads/fortyguard-heat-intelligence-report.pdf` | Copy of `data/raw/heat_intelligence/<sha256>.pdf`. |
| `data/derived/summary.json` | Run summary (per-date diagnostics/zones, Sites by date, env, land cover, provenance, file list) for humans/README. |

On export, legacy public satellite images `web/public/data/satellite/bethune-elementary.png`
and `matthew-henson-park.png` are removed after the new Site assets are written
(legacy raw JSON remains in `data/raw/`).

Derivation rules (fixed by `docs/data-contract.md`):

- **Per Study Date, independently**: 5,135 tiles per date; Heat Severity Score = equal-weight mean of average-rank percentile ranks of `snapshot_temp_c` and `exceedance_hours` within that date's tiles; ties share the average 1-based rank; `percentile = 100*(avg_rank-1)/(n-1)` (n==1 -> 50); score rounded to 1 decimal. Scores are comparable only within the AOI and that Study Date.
- **Bands**: Low <25, Moderate 25–<50, High 50–<75, Extreme >=75 (applied to the rounded score).
- **Heat Zones**: `StandardScaler` + `KMeans(n_clusters=4, random_state=42, n_init=10)` per date; clusters labelled from raw centroid means (top two mean Snapshot temp = Hot, bottom two = Cooler; within each pair higher mean Exceedance = Persistent, lower = Brief); ties broken by KMeans cluster index; zone ids `[Hot & Persistent, Hot & Brief, Cooler & Persistent, Cooler & Brief]`. All four zone entries are always kept; empty zones have `tile_count: 0` and `null` summaries.
- **Sites**: top-level heat fields come from the primary `2025-09-20` observation; `by_date` repeats `tile_id` + tile metrics for all three dates. Attribution is point-in-polygon against that date's tiles, falling back to the nearest tile centroid.
- **Env params**: primary date 14:00 local entry; elevation from `locations[0].elevation`; GHI from `solar_irradiance.clear_sky.ghi`; AQI from `parameters["air_quality:idx"]`; anchor = 2025 containing tile's `snapshot_temp_c`.
- **Land-cover buckets**: vegetation = `tree`, `plant`, `grass`; impervious = `building`, `road, route`, `sidewalk, pavement`, `car`, `truck`, `fence`; bare = `earth, ground`; water = `sea`; other = `others` plus any unknown label. Buckets are rounded to 1 decimal and the 0.1-level rounding residual is absorbed by the bucket with the largest rounding error so they sum to 100.0. Unknown open-vocabulary labels are listed in a dynamic `meta.limitations` caveat.
- **Heat Intelligence**: anchor = highest-score tile of the primary 2025-09-20 observation (tie-break lowest tile id); request temperature = anchor tile snapshot °C converted to °F (1 decimal). The REST endpoint interprets `temperature` as °F.

## Data notes for the current dataset (v2.0 run)

All figures below come from the committed responses and are reproduced in
`data/derived/summary.json` and the bundle.

- **Tiles**: 5,135 tiles on each of the three Study Dates, covering ~50.958 km² of the ~52.9 km² AOI. Snapshot values came back in `properties.average_temperature` (5,135/5,135; no `temperature` property); Exceedance values in `properties.value` with `units: "hour"`.
- **Per-date results**:

  | Study Date | Snapshot °C | Exceedance h | Score range | Bands (Low/Moderate/High/Extreme) | Zone tile counts [0,1,2,3] |
  | --- | --- | --- | --- | --- | --- |
  | 2023-09-20 | 36.14–36.77 (64 distinct) | 5–6 (2) | 0.6–75.5 (71) | 118 / 2,423 / 2,485 / 109 | 1,476 / 2,700 / 841 / 118 |
  | 2024-09-20 | 34.95–35.29 (35 distinct) | 1–4 (3) | 1.2–79.1 (56) | 819 / 1,355 / 2,547 / 414 | 2,577 / 1,700 / 620 / 238 |
  | 2025-09-20 | 37.93–38.83 (90 distinct) | 9–11 (3) | 15.4–96.0 (136) | 801 / 1,961 / 1,577 / 796 | 797 / 966 / 944 / 2,428 |

  All four zones are populated on every date; no date collapsed to a uniform field.

- **Sites** (all three fall inside a returned tile by point-in-polygon on all three dates; no nearest-centroid fallback):
  - `phoenix-sky-harbor-airport` — tile 430; 2023: 43.3 Moderate (Hot & Brief); 2024: 33.5 Moderate (Hot & Persistent); 2025: 38.1 Moderate (Cooler & Persistent), 38.25 °C, 10 h.
  - `arizona-state-capitol` — tile 2002; 2023: 72.3 High (Hot & Persistent); 2024: 59.6 High (Hot & Persistent); 2025: 95.0 Extreme (Hot & Persistent), 38.82 °C, 11 h.
  - `enchanted-island` — tile 4683; 2023: 68.0 High (Hot & Persistent); 2024: 38.4 Moderate (Hot & Persistent); 2025: 51.5 High (Cooler & Brief), 38.72 °C, 9 h.
- **Env params (2025-09-20 14:00 local)**:
  - airport: anchor 38.25 °C, apparent 39.7 °C, wet-bulb 22.7 °C, RH 24.9 %, AQI 54.5, GHI 771.31 W/m², elevation 342 m.
  - capitol: anchor 38.82 °C, apparent 40.1 °C, wet-bulb 23.0 °C, RH 25.3 %, AQI 54.5, GHI 771.81 W/m², elevation 335 m.
  - enchanted-island: anchor 38.72 °C, apparent 39.3 °C, wet-bulb 22.5 °C, RH 24.6 %, AQI 54.5, GHI 771.47 W/m², elevation 334 m.
- **Satellite / land cover** (all 3 requests completed; PNG 395×395; `image_year` and `image_date` are `null`, `imagery_date_status: "unavailable"` for all):
  - airport: segments `runway` 21.69 %, `others` 78.31 %. `runway` is outside the fixed bucket classes, so per the bucket rules `other_pct` is 100.0 % (documented in a dynamic limitation in `meta.limitations`). 91,729 bytes.
  - capitol: impervious 88.7 %, vegetation 8.4 %, bare 2.7 %, water 0.0 %, other 0.2 %. 94,220 bytes.
  - enchanted-island: impervious 33.2 %, vegetation 65.2 %, bare 0.0 %, water 0.0 %, other 1.6 %. 127,098 bytes.
- **Heat Intelligence**: anchor tile `84` (score 96.0 Extreme, 38.83 °C, 11 h), centroid 33.429677, -112.081845; request temperature 101.9 °F. PDF 795,644 bytes saved at `data/raw/heat_intelligence/e1d7bca5…pdf` and copied to `web/public/downloads/fortyguard-heat-intelligence-report.pdf`.
- **Rerun check**: both `python pipeline/run.py --offline` and a keyed run with a warm cache complete with exit 0, 13 cache HITs and **0 paid POSTs**.

## Tests

```bash
python -m unittest discover -s pipeline -p "test_*.py"
```

Covers percentile ranks (ties, n=1), band boundaries, zone labelling and the
degenerate-collapse case, point-in-polygon / nearest-centroid fallback, env
params timestamp picking and null preservation, satellite PNG/JPEG decoding and
label bucketing, heatmap join/unit/property selection, schema v2.0 bundle
assembly and validation (observations mirror, by_date, legacy-copy rejection,
satellite failure handling, unknown land-cover label caveat), canonical
request-key hashing, signed-URL redaction, status-payload variants, cache reuse
without a client, and the new-credit cap guard.
