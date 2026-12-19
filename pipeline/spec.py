"""Fixed domain constants for Heat Brief PHX (schema v2.0, docs/data-contract.md).

These values are deliberately hardcoded: the AOI, Study Dates, Sites, budget
and methodology copy are part of the product contract and must not drift
between runs.
"""

from __future__ import annotations

# --- Study design -----------------------------------------------------------
STUDY_DATES = ["2023-09-20", "2024-09-20", "2025-09-20"]
STUDY_DATE = "2025-09-20"  # primary / latest Study Date
STUDY_DATE_LABELS = {"2023-09-20": "2023", "2024-09-20": "2024", "2025-09-20": "2025"}
SNAPSHOT_TIME_LOCAL = "14:00"
TIMEZONE = "America/Phoenix"
TIMEZONE_LABEL = "MST (UTC\u22127)"  # U+2212 minus sign, per data contract
EXCEEDANCE_THRESHOLD_C = 35
EXCEEDANCE_DIRECTION = "above"
GRANULARITY_M = 100
SCHEMA_VERSION = "2.0"
METHODOLOGY_VERSION = "2.0"

# --- AOI ---------------------------------------------------------------------
AOI = {
    "id": "central-phoenix-airport-capitol-encanto",
    "name": "Central Phoenix",
    "place": "Arizona",
    "description": (
        "A ~53 km\u00b2 study area spanning Phoenix Sky Harbor International Airport, "
        "the Arizona State Capitol, and Enchanted Island Amusement Park at Encanto Park."
    ),
    "bounds": {"west": -112.1032, "east": -112.0008, "south": 33.42885, "north": 33.47899},
    "center": {"lat": 33.45392, "lon": -112.052},
    "approximate_area_km2": 52.9,
    "polygon": {
        "type": "Polygon",
        "coordinates": [
            [
                [-112.1032, 33.42885],
                [-112.0008, 33.42885],
                [-112.0008, 33.47899],
                [-112.1032, 33.47899],
                [-112.1032, 33.42885],
            ]
        ],
    },
}

# Closed AOI ring in [lon, lat] order used for heatmap requests.
AOI_RING = AOI["polygon"]["coordinates"][0]

# --- Sites (order is part of the contract: airport, capitol, amusement park) --
SITES = [
    {
        "id": "phoenix-sky-harbor-airport",
        "name": "Phoenix Sky Harbor International Airport",
        "role": "airport",
        "role_label": "Airport",
        "address": "3400 E Sky Harbor Blvd, Phoenix, AZ 85034",
        "coordinates": {"lat": 33.43285, "lon": -112.00679},
    },
    {
        "id": "arizona-state-capitol",
        "name": "Arizona State Capitol",
        "role": "capitol",
        "role_label": "Capitol",
        "address": "1700 W Washington St, Phoenix, AZ 85007",
        "coordinates": {"lat": 33.44812, "lon": -112.09721},
    },
    {
        "id": "enchanted-island",
        "name": "Enchanted Island Amusement Park",
        "role": "amusement_park",
        "role_label": "Amusement park",
        "address": "1202 W Encanto Blvd, Phoenix, AZ 85007",
        "coordinates": {"lat": 33.47499, "lon": -112.08788},
    },
]

REFERENCE_POINTS: list[dict] = []

# --- Approved credit ledger (exactly 85,820 new credits; cap 100,000) ---------
CREDITS = {
    "heatmap_snapshot": 4220,
    "heatmap_exceedance": 4220,
    "env_params": 2900,
    "satellite": 14400,
    "heat_intelligence": 8600,
}
HEATMAP_REQUESTS = len(STUDY_DATES) * 2
TOTAL_BUDGET_CREDITS = (
    CREDITS["heatmap_snapshot"] * len(STUDY_DATES)
    + CREDITS["heatmap_exceedance"] * len(STUDY_DATES)
    + CREDITS["env_params"] * len(SITES)
    + CREDITS["satellite"] * len(SITES)
    + CREDITS["heat_intelligence"]
)
assert TOTAL_BUDGET_CREDITS == 85820, TOTAL_BUDGET_CREDITS
PRIOR_CREDITS_SPENT = 54540  # legacy v1 bundle spend, kept in data/raw only
assert PRIOR_CREDITS_SPENT == 54540
TOTAL_CREDITS_SPENT = PRIOR_CREDITS_SPENT + TOTAL_BUDGET_CREDITS
assert TOTAL_CREDITS_SPENT == 140360

# --- Heat Intelligence -------------------------------------------------------
HEAT_INTELLIGENCE_ANALYSES = ["environmental", "urban"]
HEAT_INTELLIGENCE_TITLE = "FortyGuard Heat Intelligence Report"

# Fallback explicit analysis list for env_params if the API rejects the request
# that omits ``analysis``. Only used on an HTTP 400 (not charged).
ENV_PARAMS_FALLBACK_ANALYSIS = [
    "apparent_temperature",
    "wet_bulb_temperature",
    "relative_humidity",
    "air_quality",
    "solar_irradiance",
]


# --- Request bodies (canonical inputs to the request-key hash) -----------------
def _aoi_geojson() -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {"type": "Polygon", "coordinates": [AOI_RING]},
            }
        ],
    }


def heatmap_snapshot_body(study_date: str = STUDY_DATE) -> dict:
    return {
        "polygon_aoi": _aoi_geojson(),
        "date_time": {"start_date": study_date, "filter_type": 1, "start_time": SNAPSHOT_TIME_LOCAL},
        "granularity": GRANULARITY_M,
        "analytic_type": "tcm",
    }


def heatmap_exceedance_body(study_date: str = STUDY_DATE) -> dict:
    return {
        "polygon_aoi": _aoi_geojson(),
        "date_time": {"start_date": study_date, "filter_type": 3},
        "granularity": GRANULARITY_M,
        "analytic_type": "exceedance",
        "threshold": EXCEEDANCE_THRESHOLD_C,
        "direction": EXCEEDANCE_DIRECTION,
    }


def env_params_body(lat: float, lon: float, anchor_temperature_c: float, analysis: list[str] | None = None) -> dict:
    body = {
        "latitude": lat,
        "longitude": lon,
        "temperature": anchor_temperature_c,
        "date_time": {"start_date": STUDY_DATE, "filter_type": 1, "start_time": SNAPSHOT_TIME_LOCAL},
    }
    if analysis is not None:
        body["analysis"] = list(analysis)
    return body


def satellite_body(lat: float, lon: float) -> dict:
    return {
        "sat": {"latitude": lat, "longitude": lon},
        "date_time": {"start_date": STUDY_DATE, "filter_type": 3},
        "granularity": GRANULARITY_M,
    }


def heat_intelligence_body(lat: float, lon: float, temperature_f: float) -> dict:
    return {
        "latitude": lat,
        "longitude": lon,
        "temperature": temperature_f,
        "date": STUDY_DATE,
        "analysis": list(HEAT_INTELLIGENCE_ANALYSES),
    }


# --- Public output locations --------------------------------------------------
BUNDLE_CANONICAL_REL = "data/derived/heat-brief-phx.json"
BUNDLE_PUBLIC_REL = "web/public/data/heat-brief-phx.json"
SUMMARY_REL = "data/derived/summary.json"
REPORT_PUBLIC_URL = "/downloads/fortyguard-heat-intelligence-report.pdf"
SATELLITE_PUBLIC_DIR_REL = "web/public/data/satellite"
SATELLITE_PUBLIC_URL_PREFIX = "/data/satellite"
LEGACY_PUBLIC_SATELLITE_FILES = [
    "bethune-elementary.png",
    "matthew-henson-park.png",
]

# --- Land-cover buckets (docs/data-contract.md) ------------------------------
BUCKET_LABELS = {
    "tree": "vegetation",
    "plant": "vegetation",
    "grass": "vegetation",
    "building": "impervious",
    "road, route": "impervious",
    "sidewalk, pavement": "impervious",
    "car": "impervious",
    "truck": "impervious",
    "fence": "impervious",
    "earth, ground": "bare",
    "sea": "water",
    "others": "other",
}

# --- Citations (none in v2.0; the UI hides the citations block when empty) -----
CITATIONS: list[dict] = []

# --- Methodology copy -----------------------------------------------------------
METHODOLOGY = {
    "score": (
        "Heat Severity Score is a relative 0\u2013100 index computed across the tiles of this AOI "
        "independently for each Study Date (2023-09-20, 2024-09-20 and 2025-09-20). For each Study "
        "Date it is the equal-weight mean of two average-rank percentile ranks: Snapshot temperature "
        "at 14:00 local time and Exceedance (hours strictly above 35 \u00b0C during that local day). "
        "Ties share the average 1-based rank and percentile = 100 \u00d7 (average rank \u2212 1) / "
        "(n \u2212 1); the score is rounded to one decimal. It measures heat exposure only \u2014 "
        "never vulnerability or health risk \u2014 and is comparable only within the same AOI and "
        "Study Date."
    ),
    "bands": [
        {"label": "Low", "min": 0, "max": 25},
        {"label": "Moderate", "min": 25, "max": 50},
        {"label": "High", "min": 50, "max": 75},
        {"label": "Extreme", "min": 75, "max": 100},
    ],
    "zones": (
        "Heat Zones are computed independently for each Study Date. Tiles are grouped with K-means "
        "clustering (k = 4, random_state = 42, n_init = 10) on the two tile features after "
        "standardizing Snapshot temperature and Exceedance to zero mean and unit variance. Clusters "
        "are labelled deterministically from their raw centroid means: the two clusters with the "
        "highest mean Snapshot temperature are Hot and the other two Cooler; within each pair, the "
        "higher mean Exceedance is Persistent and the lower is Brief. Zone ids follow the order "
        "Hot & Persistent (0), Hot & Brief (1), Cooler & Persistent (2), Cooler & Brief (3). All "
        "four zone entries are always kept: when the tile features are degenerate or uniform the "
        "clusters can collapse to a single populated zone, and empty zones have tile_count 0 with "
        "null summaries."
    ),
    "units": "Raw values are stored as returned by the API (\u00b0C); the interface displays \u00b0C first with \u00b0F secondary.",
    "data_caveats": [
        "Relative index within each date: the Heat Severity Score, Heat Severity Bands and Heat Zones are computed independently per Study Date and are comparable only within this AOI and that Study Date, not across dates or other areas.",
        "Exposure only: the score describes heat exposure, not health risk or social vulnerability.",
        "Environmental parameters come from a coarse gridded model sampled at one point per Site for the primary Study Date 2025-09-20 at 14:00 local time; apparent temperature is anchored to the containing tile's Snapshot temperature, so it partly reflects that anchor, and heat index is not included.",
        "Land-cover classes are model estimates from satellite image segmentation with an open-vocabulary label set; the imagery date may be null, and a Site's land_cover is null when satellite data is unavailable.",
        "Heat and Exceedance are reported on 100 m tiles for the three Study Dates (2023-09-20, 2024-09-20 and 2025-09-20); Snapshot is 14:00 local time and Exceedance is hours strictly above 35 \u00b0C over the local calendar day. They are not live conditions or a forecast.",
    ],
}

# --- Limitations (plain-language, meta.limitations) ------------------------------
LIMITATIONS = [
    "Heat Severity Score, Heat Severity Bands and Heat Zones are relative to this AOI and to each Study Date separately; each of the three Study Dates (2023-09-20, 2024-09-20, 2025-09-20) is scored on its own, so values must not be compared across dates or with other areas.",
    "Scores measure heat exposure only. They are not a health-risk, vulnerability or danger score.",
    "Environmental parameters (apparent temperature, wet-bulb temperature, relative humidity, air quality, solar irradiance) come from a coarse gridded model sampled at a single point per Site for the primary Study Date 2025-09-20 at 14:00 local time. Apparent temperature is anchored to the containing tile's Snapshot temperature, so it partly reflects that anchor; heat index is not included.",
    "Land-cover percentages are model estimates from satellite image segmentation with an open-vocabulary class list; \u201cother\u201d may include unclassified surfaces, and the imagery date (image_date, image_year) may be null. A Site's land_cover is null if satellite data was unavailable.",
    "Heat and Exceedance values are reported on 100 m tiles, so each value is an area average rather than conditions at a specific doorway, runway, plaza or walkway.",
    "Each Study Date is a single-day snapshot in Phoenix local time (Snapshot at 14:00; Exceedance counts hours strictly above 35 \u00b0C over the local calendar day); the brief is not live, not a forecast and not suitable for real-time heat warnings.",
    "The FortyGuard Heat Intelligence report is narrative context anchored at the highest-score tile centroid of the primary 2025-09-20 Study Date; it is not an input to the Heat Severity Score, bands or zones.",
    "Environmental parameters and land cover are attached to Sites for the primary Study Date 2025-09-20 only; earlier Study Dates include Site heat metrics only.",
]
