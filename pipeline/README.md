# Heat Brief PHX — data pipeline

Cache-first Python pipeline that turns FortyGuard API responses into the static
bundle consumed by the frontend. See `docs/data-contract.md` for the bundle
contract and `docs/adr/0001-cache-first-static-architecture.md` for the design
rationale.

```
pipeline/
  run.py          single entrypoint: fetch (cache-first) -> derive -> export -> verify
  fortyguard.py   API client, canonical request keys, raw cache, report download
  derive.py       Heat Severity Score, bands, Heat Zones, site attribution, bundle, validation
  spec.py         fixed domain constants (AOI, Sites, study design, budget, context, citations)
  test_derive.py  unit tests for the derivation rules and cache keying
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
- **Rerunning makes zero paid calls**: every request is keyed by the SHA-256 of the canonical JSON of `{"endpoint", "body"}`; a completed response in `data/raw/` is reused. With a warm cache the pipeline runs without any key at all.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Full success; bundle exported and validated. |
| 2 | Guardrail stop: a required API call failed (or offline cache miss). Nothing further was spent; cached responses are kept. |
| 3 | Bundle exported but the Heat Intelligence report failed (bundle has `heat_intelligence: null`; provenance credits reflect actual spend). |
| 4 | Bundle validation failed (see logged `VALIDATION:` lines). |
| 5 | Unexpected pipeline error (for example an ambiguous POST outcome). |

## Approved budget — exactly 54,540 credits

| Product | Requests | Unit | Credits |
| --- | --- | --- | ---: |
| `heatmap_snapshot` (`analytic_type: tcm`, `filter_type: 1`, `start_time: 14:00`, `granularity: 100`) | 1 | 4,220 | 4,220 |
| `heatmap_exceedance` (`analytic_type: exceedance`, `threshold: 35`, `direction: above`, `filter_type: 3`, `granularity: 100`) | 1 | 4,220 | 4,220 |
| `env_params` (one per Site; anchor = containing tile's raw snapshot °C) | 3 | 2,900 | 8,700 |
| `satellite` (school and park only; transit Site has `land_cover: null`) | 2 | 14,400 | 28,800 |
| `heat_intelligence` (anchored at highest-score tile centroid, temperature in °F) | 1 | 8,600 | 8,600 |
| **Total** | **8** | | **54,540** |

Order matters: snapshot first (anchor temperatures), then Exceedance (guardrail:
if it fails the pipeline stops before env_params / satellite / report), then
env_params, satellite, and the Heat Intelligence report last.

## Cache layout (`data/raw/`)

```
data/raw/<product>/<sha256>.json             completed record
data/raw/<product>/<sha256>.pending.json     submitted activity awaiting completion (resume polling)
data/raw/<product>/<sha256>.failed.json      terminal Failed payload, kept for audit
data/raw/heat_intelligence/<sha256>.pdf      downloaded Heat Intelligence report
data/raw/heat_intelligence/<sha256>.pending_download.json   transient: link held only while the PDF downloads
```

A completed record contains `request_key`, `product`, `endpoint`, `request_body`,
`activity_id`, `status`, `submitted_at`, `fetched_at`, `credits`, and the raw
completed `response` (never request headers or the API key).

Resilience rules:

- **Pending activity**: if the process dies while polling, the `.pending.json` marker lets the next run resume polling the same activity instead of submitting (and paying for) a new one.
- **Ambiguous POST**: transport errors or HTTP 5xx on POST are *not* retried automatically (`AmbiguousSubmitError`); check the API dashboard before rerunning.
- **Failed task**: the failed payload is saved as `.failed.json` and the pending marker is removed. Failed tasks are free per the API docs, so a rerun may resubmit.
- **Heat Intelligence link**: the completed result's `download_link` is a temporary signed URL. It is never logged and never stored in the committed raw JSON (redacted to `<redacted:signed-url>`). The PDF is downloaded immediately; if that download is interrupted, the transient `pending_download.json` marker lets a rerun retry the download without a new paid call, and the marker is deleted once the PDF is saved.
- **Do not delete a cached record to "refresh"** unless you intend to spend its credits again. Delete `data/raw/<product>/<sha256>.json` only deliberately.

## Outputs

| File | Notes |
| --- | --- |
| `data/derived/heat-brief-phx.json` | Canonical bundle (validated against the contract). |
| `web/public/data/heat-brief-phx.json` | Byte-identical copy served by the frontend. |
| `web/public/data/satellite/<site_id>.png\|jpg` | Satellite original image per Site (school, park); re-extracted from the raw cache on every run. |
| `web/public/downloads/fortyguard-heat-intelligence-report.pdf` | Copy of `data/raw/heat_intelligence/<sha256>.pdf`. |
| `data/derived/summary.json` | Small run summary (ranges, zone counts, Sites, provenance, file list) for humans/README. |

Derivation rules (fixed by `docs/data-contract.md`):

- **Heat Severity Score**: equal-weight mean of average-rank percentile ranks of `snapshot_temp_c` and `exceedance_hours` across AOI tiles; ties share the average 1-based rank; `percentile = 100*(avg_rank-1)/(n-1)` (n==1 -> 50); score rounded to 1 decimal.
- **Bands**: Low <25, Moderate 25–<50, High 50–<75, Extreme >=75 (applied to the rounded score).
- **Heat Zones**: `StandardScaler` + `KMeans(n_clusters=4, random_state=42, n_init=10)`; clusters labelled from raw centroid means (top two mean Snapshot temp = Hot, bottom two = Cooler; within each pair higher mean Exceedance = Persistent, lower = Brief); ties broken by KMeans cluster index; zone ids `[Hot & Persistent, Hot & Brief, Cooler & Persistent, Cooler & Brief]`.
- **Site attribution**: point-in-polygon against tile geometry; fallback nearest tile centroid.
- **Land-cover buckets**: vegetation = `tree`, `plant`, `grass`; impervious = `building`, `road, route`, `sidewalk, pavement`, `car`, `truck`, `fence`; bare = `earth, ground`; water = `sea`; other = `others` plus unknown labels. Buckets are rounded to 1 decimal and the 0.1-level rounding residual is absorbed by the bucket with the largest rounding error so they sum to 100.0.
- **Heat Intelligence**: request temperature = anchor tile snapshot °C converted to °F (1 decimal). The REST endpoint interprets `temperature` as °F.

## Data notes for the current dataset (2025-09-20 run)

These are properties of the FortyGuard responses, documented in the bundle's
`meta.limitations` and `data/derived/summary.json`:

1. **Coarse catalog-cell values**: both heatmaps return 131 tiles, but every
   tile maps to the same catalog cell (`value_representation: "nearest_catalog_cell"`):
   Snapshot 38.81 °C (`properties.average_temperature`) and Exceedance 11 h.
   Under the fixed rules every tile ties -> percentile 50 on both features ->
   Heat Severity Score **50.0 (High)** for all tiles, and KMeans collapses to a
   single populated cluster (tiles all in zone 0 "Hot & Persistent").
2. **Empty zones**: zones 1–3 have `tile_count: 0` and `null` summary fields
   (`mean_*`, `min_*`, `max_*`), because they have no member tiles. Consumers
   must handle `tile_count === 0` / `null` zone summaries.
3. **Tile coverage**: the 131 tiles cover ~1.32 km² of the 1.93 km² AOI (the
   western edge has no tiles). Bethune Elementary lies outside tile coverage
   and uses the nearest tile centroid (tile 30, ~307 m); the park and transit
   Sites fall inside tiles 94 and 44.
4. **Imagery date unavailable**: satellite `image_year` and `image_date` are
   `null` for both Sites (`imagery_date_status: "unavailable"`); the park
   segmentation includes an open-vocabulary `sky` label, bucketed into
   `other_pct`.
5. **Anchor tile**: all tiles tie at score 50.0, so the lowest tile id (`"0"`,
   centroid 33.433951, -112.088005) anchors the Heat Intelligence report at
   38.81 °C -> **101.9 °F**.

## Tests

```bash
python -m unittest discover -s pipeline -p "test_*.py"
```

Covers percentile ranks (ties, n=1), band boundaries, zone labelling and the
degenerate-collapse case, point-in-polygon / nearest-centroid fallback, env
params timestamp picking and null preservation, satellite PNG/JPEG decoding and
label bucketing, heatmap join/unit checks, canonical request-key hashing,
signed-URL redaction, status-payload variants, and cache reuse without a client.
