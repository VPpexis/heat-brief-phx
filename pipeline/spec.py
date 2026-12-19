"""Fixed domain constants for Heat Brief PHX (from docs/data-contract.md).

These values are deliberately hardcoded: the AOI, Study Date, Sites, budget and
context copy are part of the product contract and must not drift between runs.
"""

from __future__ import annotations

# --- Study design -----------------------------------------------------------
STUDY_DATE = "2025-09-20"
SNAPSHOT_TIME_LOCAL = "14:00"
TIMEZONE = "America/Phoenix"
TIMEZONE_LABEL = "MST (UTC\u22127)"  # U+2212 minus sign, per data contract
EXCEEDANCE_THRESHOLD_C = 35
EXCEEDANCE_DIRECTION = "above"
GRANULARITY_M = 100
SCHEMA_VERSION = "1.0"
METHODOLOGY_VERSION = "1.0"

# --- AOI ---------------------------------------------------------------------
AOI = {
    "id": "central-city-south",
    "name": "Central City South",
    "place": "Phoenix, Arizona",
    "description": (
        "A rectangular ~1.93 km² area in south-central Phoenix, Arizona, around 7th Avenue, "
        "Buckeye Road and Central Avenue, containing Bethune Elementary, Matthew Henson Park "
        "and the Buckeye/Central Ave light rail station."
    ),
    "bounds": {"west": -112.0925, "east": -112.0728, "south": 33.4320, "north": 33.4415},
    "center": {"lat": 33.4368, "lon": -112.0827},
    "approximate_area_km2": 1.93,
    "polygon": {
        "type": "Polygon",
        "coordinates": [
            [
                [-112.0925, 33.4320],
                [-112.0728, 33.4320],
                [-112.0728, 33.4415],
                [-112.0925, 33.4415],
                [-112.0925, 33.4320],
            ]
        ],
    },
}

# Closed AOI ring in [lon, lat] order used for heatmap requests.
AOI_RING = AOI["polygon"]["coordinates"][0]

# --- Sites (order is part of the contract: school, park, transit) ------------
SITES = [
    {
        "id": "bethune-elementary",
        "name": "Bethune Elementary",
        "role": "school",
        "role_label": "School",
        "address": "1310 S 15th Ave, Phoenix, AZ 85007",
        "coordinates": {"lat": 33.4354, "lon": -112.0913},
        "has_satellite": True,
    },
    {
        "id": "matthew-henson-park",
        "name": "Matthew Henson Park / Vernell Coleman Recreation Center",
        "role": "park",
        "role_label": "Park",
        "address": "803\u2013830 W Tonto St, Phoenix, AZ 85007",
        "coordinates": {"lat": 33.4394, "lon": -112.0843},
        "has_satellite": True,
    },
    {
        "id": "buckeye-central-station",
        "name": "Buckeye/Central Ave station (B Line)",
        "role": "transit",
        "role_label": "Transit",
        "address": "Central Ave & Buckeye Rd, Phoenix, AZ 85007",
        "coordinates": {"lat": 33.4363, "lon": -112.0737},
        "has_satellite": False,
    },
]

REFERENCE_POINTS = [
    {
        "id": "7th-ave-buckeye-hub",
        "name": "7th Ave & Buckeye Rd bus hub",
        "coordinates": {"lat": 33.4370, "lon": -112.0826},
        "note": "Shown for context only; not a measured Site.",
    }
]

# --- Approved credit ledger (exactly 54,540 credits, no other paid calls) ----
CREDITS = {
    "heatmap_snapshot": 4220,
    "heatmap_exceedance": 4220,
    "env_params": 2900,
    "satellite": 14400,
    "heat_intelligence": 8600,
}
TOTAL_BUDGET_CREDITS = (
    CREDITS["heatmap_snapshot"]
    + CREDITS["heatmap_exceedance"]
    + CREDITS["env_params"] * len(SITES)
    + CREDITS["satellite"] * sum(1 for s in SITES if s["has_satellite"])
    + CREDITS["heat_intelligence"]
)
assert TOTAL_BUDGET_CREDITS == 54540, TOTAL_BUDGET_CREDITS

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


def heatmap_snapshot_body() -> dict:
    return {
        "polygon_aoi": _aoi_geojson(),
        "date_time": {"start_date": STUDY_DATE, "filter_type": 1, "start_time": SNAPSHOT_TIME_LOCAL},
        "granularity": GRANULARITY_M,
        "analytic_type": "tcm",
    }


def heatmap_exceedance_body() -> dict:
    return {
        "polygon_aoi": _aoi_geojson(),
        "date_time": {"start_date": STUDY_DATE, "filter_type": 3},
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

# --- Citations -----------------------------------------------------------------
CITATIONS = [
    {
        "id": "mcdph-2025-heat-deaths",
        "label": "Maricopa County Department of Public Health, 2025 Heat-Related Deaths Report",
        "url": "https://www.maricopa.gov/ArchiveCenter/ViewFile/Item/6510",
    },
    {
        "id": "cdc-atsdr-svi-2022",
        "label": "CDC/ATSDR Social Vulnerability Index 2022 Documentation",
        "url": "https://www.atsdr.cdc.gov/place-health/php/svi/svi-data-documentation-download.html",
    },
    {
        "id": "adhs-azsvi",
        "label": "Arizona Department of Health Services, Arizona Social Vulnerability Index (AZSVI)",
        "url": "https://adhsgis.maps.arcgis.com/home/item.html?id=4d003f3686be44cfb846ba5362d133bb",
    },
    {
        "id": "census-reporter-acs-2020-24",
        "label": "Census Reporter, American Community Survey 2020\u20132024 5-year estimates",
        "url": "https://censusreporter.org/",
    },
    {
        "id": "shade-phoenix-2025",
        "label": "City of Phoenix, Shade Phoenix Plan (2025)",
        "url": "https://www.phoenix.gov/content/dam/phoenix/heatsite/documents/BP_ShadePhoenixPlan_Report_031025_EN.pdf",
    },
    {
        "id": "valley-metro-south-central",
        "label": "Valley Metro, South Central Extension/Downtown Hub",
        "url": "https://www.valleymetro.org/project/south-central-extension-downtown-hub",
    },
    {
        "id": "phoenix-south-central-tod",
        "label": "City of Phoenix, South Central TOD Community Plan: Implementation Efforts",
        "url": "https://www.phoenix.gov/administration/departments/pdd/growth-infrastructure/transit-oriented-communities/south-central.html",
    },
]

# --- Context block (hardcoded copy required by docs/data-contract.md) ----------
CONTEXT = {
    "why_this_aoi": [
        {
            "title": "ZIP 85007 recorded 26 heat-related deaths in 2025",
            "body": (
                "The Maricopa County Department of Public Health 2025 heat-related deaths report lists "
                "ZIP 85007 with 26 deaths by injury ZIP code \u2014 the largest count in its ZIP table. "
                "This is a place-of-injury ZIP count that includes downtown-west/Capitol and unhoused "
                "residents, not a neighborhood death rate."
            ),
            "citation_ids": ["mcdph-2025-heat-deaths"],
        },
        {
            "title": "Core census tracts rank among the most socially vulnerable",
            "body": (
                "Census tracts 1143.02 and 1148 have CDC/ATSDR Social Vulnerability Index overall scores "
                "of 0.936 and 0.974. An estimated 42\u201349% of residents have three or more "
                "heat-vulnerability factors (ACS 2020\u201324 / SVI 2022 / ADHS AZSVI; the sources use "
                "different data vintages)."
            ),
            "citation_ids": ["cdc-atsdr-svi-2022", "adhs-azsvi", "census-reporter-acs-2020-24"],
        },
        {
            "title": "Among the lowest tree canopy in Phoenix",
            "body": (
                "The City of Phoenix Shade Phoenix Plan (2025) finds tree canopy is lowest in Central "
                "City South, much of West Phoenix and along the I-17 corridor, often under 8% and "
                "sometimes under 5%. The Central City village averages 5.7% tree canopy."
            ),
            "citation_ids": ["shade-phoenix-2025"],
        },
        {
            "title": "New light rail meets a hot last mile",
            "body": (
                "The Buckeye/Central Ave B Line station opened on June 7, 2025 (Valley Metro), and "
                "City of Phoenix transit-oriented development planning for the South Central corridor "
                "runs through December 2026. The brief frames the school \u2194 park \u2194 transit "
                "\u201clast mile\u201d as a shade and heat-exposure story."
            ),
            "citation_ids": ["valley-metro-south-central", "phoenix-south-central-tod"],
        },
    ]
}

# --- Methodology copy -----------------------------------------------------------
METHODOLOGY = {
    "score": (
        "Heat Severity Score is a relative 0\u2013100 index computed across the tiles of this AOI on the "
        "Study Date. It is the equal-weight mean of two average-rank percentile ranks: Snapshot "
        "temperature at 14:00 local time and Exceedance (hours strictly above 35 \u00b0C during the day). "
        "Ties share the average 1-based rank and percentile = 100 \u00d7 (average rank \u2212 1) / "
        "(n \u2212 1); the score is rounded to one decimal. It measures heat exposure only \u2014 never "
        "vulnerability or health risk \u2014 and is comparable only within the same AOI and Study Date."
    ),
    "bands": [
        {"label": "Low", "min": 0, "max": 25},
        {"label": "Moderate", "min": 25, "max": 50},
        {"label": "High", "min": 50, "max": 75},
        {"label": "Extreme", "min": 75, "max": 100},
    ],
    "zones": (
        "Heat Zones group tiles with K-means clustering (k = 4, random_state = 42, n_init = 10) on "
        "the two tile features after standardizing Snapshot temperature and Exceedance to zero mean "
        "and unit variance. Clusters are labelled deterministically from their raw centroid means: the "
        "two clusters with the highest mean Snapshot temperature are Hot and the other two Cooler; "
        "within each pair, the higher mean Exceedance is Persistent and the lower is Brief. Zone ids "
        "follow the order Hot & Persistent (0), Hot & Brief (1), Cooler & Persistent (2), Cooler & "
        "Brief (3)."
    ),
    "units": "Raw values are stored as returned by the API (\u00b0C); the interface displays \u00b0C first with \u00b0F secondary.",
    "data_caveats": [
        "Relative index: the Heat Severity Score, Heat Severity Bands and Heat Zones are comparable only within this AOI and Study Date, not across neighborhoods or dates.",
        "Exposure only: the score describes heat exposure, not health risk or social vulnerability; read it alongside the context indicators.",
        "Environmental parameters come from a coarse gridded model sampled at one point per Site; apparent temperature is anchored to the containing tile's Snapshot temperature, so it partly reflects that anchor, and heat index is not included.",
        "Land-cover classes are model estimates from satellite image segmentation with an open-vocabulary label set; the imagery date may be null, and only the school and park Sites have satellite coverage (the transit Site has none).",
        "Heat and Exceedance are reported on 100 m tiles for a single Study Date (snapshot 14:00 local; Exceedance = hours strictly above 35 \u00b0C); they are not live conditions or a forecast.",
    ],
}

# --- Limitations (plain-language, meta.limitations) ------------------------------
LIMITATIONS = [
    "Heat Severity Score is a relative index for this AOI on 2025-09-20 only; do not compare scores, bands or zones across neighborhoods, dates or studies.",
    "Scores measure heat exposure only. They are not a health-risk, vulnerability or danger score, and should be read alongside the context indicators before prioritizing action.",
    "Environmental parameters (apparent temperature, wet-bulb temperature, relative humidity, air quality, solar irradiance) come from a coarse gridded model sampled at a single point per Site; the apparent temperature is anchored to the containing tile's Snapshot temperature, so it partly reflects that anchor. Heat index is not included.",
    "Land-cover percentages come from a satellite image segmentation model with an open-vocabulary class list; they are model estimates, \u201cother\u201d may include unclassified surfaces, and the imagery date (image_date) may be missing. Only the school and park Sites have satellite imagery; the transit Site has no land-cover record.",
    "Heat and Exceedance layers use 100 m tiles, so each value is an area average rather than conditions at a specific doorway, platform or playground.",
    "Every observation is for a single Study Date (2025-09-20) in Phoenix local time; the brief is not live, not a forecast and not suitable for real-time heat warnings.",
    "The FortyGuard Heat Intelligence report is narrative context anchored at the highest-score tile centroid; it is not an input to the Heat Severity Score, bands or zones.",
    "Walking routes and street-level exposure between the school, park and transit stop were not modeled; the 7th Ave & Buckeye Rd bus hub is shown for orientation only and is not a measured Site.",
]
