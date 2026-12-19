"""Derivation rules for Heat Brief PHX (see docs/data-contract.md).

Turns cached FortyGuard responses into the schema v2.0 bundle (three Study
Dates, computed independently per date):

* Heat Severity Score  - equal-weight mean of average-rank percentiles of
  Snapshot temperature and Exceedance hours across the AOI tiles.
* Heat Severity Bands  - Low <25, Moderate 25-<50, High 50-<75, Extreme >=75.
* Heat Zones           - StandardScaler + KMeans(k=4, random_state=42,
  n_init=10), labelled deterministically from raw centroid means.
* Site attribution     - containing tile by point-in-polygon, falling back to
  the nearest tile centroid.
* Env params / land cover parsing, bundle assembly and validation.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import math
import re
import warnings
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

import spec
from fortyguard import FortyGuardError

ZONE_LABELS = ["Hot & Persistent", "Hot & Brief", "Cooler & Persistent", "Cooler & Brief"]
SEVERITY_BANDS = [("Low", 25.0), ("Moderate", 50.0), ("High", 75.0), ("Extreme", float("inf"))]
TEMPERATURE_KEYS = ("temperature", "average_temperature", "avg_temperature", "mean_temperature")
EXCEEDANCE_VALUE_KEYS = ("value", "exceedance_hours", "hours")
EXCEEDANCE_UNIT_OK = {"hour", "hours", "hr", "hrs", "h"}


class DataAnomaly(FortyGuardError):
    """The API returned data that violates an assumption the contract relies on."""


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def tile_sort_key(tile_id: Any) -> tuple[int, Any]:
    """Numeric ids sort numerically ('2' < '10'); other ids sort as strings."""
    s = str(tile_id).strip()
    return (0, int(s)) if s.isdigit() else (1, s)


def geometry_polygons(geom: Any) -> list[list[list[list[float]]]]:
    """Return a list of polygons (each a list of rings) for Polygon/MultiPolygon."""
    if not isinstance(geom, dict):
        return []
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if gtype == "Polygon" and isinstance(coords, list) and coords:
        return [coords]
    if gtype == "MultiPolygon" and isinstance(coords, list):
        return [poly for poly in coords if poly]
    return []


def ring_area_centroid(ring: list[list[float]]) -> tuple[float, float, float]:
    """Shoelace area (absolute, deg^2) and centroid (lon, lat) of a linear ring."""
    pts = [(float(p[0]), float(p[1])) for p in ring if isinstance(p, (list, tuple)) and len(p) >= 2]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    n = len(pts)
    if n == 0:
        return 0.0, 0.0, 0.0
    if n < 3:
        return 0.0, sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    area2 = cx = cy = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        cross = x1 * y2 - x2 * y1
        area2 += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    if abs(area2) < 1e-18:
        return 0.0, sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    return abs(area2) / 2.0, cx / (3.0 * area2), cy / (3.0 * area2)


def geometry_centroid(geom: Any) -> dict | None:
    """Area-weighted centroid of the largest polygon in a geometry."""
    best: tuple[float, float, float] | None = None
    for rings in geometry_polygons(geom):
        if not rings:
            continue
        area, lon, lat = ring_area_centroid(rings[0])
        if best is None or area > best[0]:
            best = (area, lon, lat)
    if best is None:
        return None
    return {"lat": best[2], "lon": best[1]}


def geometry_area_m2(geom: Any) -> float:
    """Approximate geodesic area in m² (equirectangular projection per polygon)."""
    total = 0.0
    for rings in geometry_polygons(geom):
        if not rings:
            continue
        ring = rings[0]
        pts = [(float(p[0]), float(p[1])) for p in ring if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        if len(pts) < 3:
            continue
        lat0 = sum(p[1] for p in pts) / len(pts)
        kx = 111320.0 * math.cos(math.radians(lat0))
        ky = 110540.0
        proj = [(p[0] * kx, p[1] * ky) for p in pts]
        a2 = 0.0
        for i in range(len(proj)):
            x1, y1 = proj[i]
            x2, y2 = proj[(i + 1) % len(proj)]
            a2 += x1 * y2 - x2 * y1
        total += abs(a2) / 2.0
    return total


def point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Ray-casting point-in-ring test; points on the boundary count as inside."""
    if not ring or len(ring) < 3:
        return False
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = float(ring[i][0]), float(ring[i][1])
        xj, yj = float(ring[j][0]), float(ring[j][1])
        # boundary tolerance ~0.1 mm
        if min(xi, xj) - 1e-9 <= lon <= max(xi, xj) + 1e-9 and min(yi, yj) - 1e-9 <= lat <= max(yi, yj) + 1e-9:
            cross = (xj - xi) * (lat - yi) - (yj - yi) * (lon - xi)
            if abs(cross) <= 1e-9 * max(1.0, abs(xj - xi), abs(yj - yi)):
                return True
        if (yi > lat) != (yj > lat):
            x_int = xi + (lat - yi) * (xj - xi) / (yj - yi)
            if lon < x_int:
                inside = not inside
        j = i
    return inside


def point_in_geometry(lon: float, lat: float, geom: Any) -> bool:
    for rings in geometry_polygons(geom):
        if not rings:
            continue
        if point_in_ring(lon, lat, rings[0]):
            if any(point_in_ring(lon, lat, hole) for hole in rings[1:]):
                continue
            return True
    return False


def distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Equirectangular distance in metres (adequate at 100 m scale)."""
    kx = 111320.0 * math.cos(math.radians((lat1 + lat2) / 2.0))
    ky = 110540.0
    return math.hypot((lon1 - lon2) * kx, (lat1 - lat2) * ky)


def _round_coords(obj: Any, ndigits: int = 6) -> Any:
    if isinstance(obj, float):
        return round(obj, ndigits)
    if isinstance(obj, list):
        return [_round_coords(v, ndigits) for v in obj]
    if isinstance(obj, tuple):
        return [_round_coords(v, ndigits) for v in obj]
    return obj


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _to_float(v: Any) -> float | None:
    if _is_number(v):
        return float(v)
    if isinstance(v, str):
        try:
            f = float(v.strip())
            return f if math.isfinite(f) else None
        except ValueError:
            return None
    return None


# ---------------------------------------------------------------------------
# Heatmap parsing
# ---------------------------------------------------------------------------
def _find_feature_list(result: Any, label: str) -> list[dict]:
    if isinstance(result, dict):
        md = result.get("map_data")
        if isinstance(md, dict) and isinstance(md.get("features"), list):
            return md["features"]
        if isinstance(result.get("features"), list):
            return result["features"]
        if isinstance(result.get("tiles"), list):
            return result["tiles"]
    if isinstance(result, list):
        return result
    raise DataAnomaly(f"{label}: result has no feature list (type={type(result).__name__})")


def _tile_id_from(feature: dict, order: int) -> str:
    props = feature.get("properties") if isinstance(feature.get("properties"), dict) else {}
    for value in (props.get("tile_id"), feature.get("id"), props.get("id"), props.get("grid_id"), props.get("cell_id")):
        if value is not None and str(value).strip() != "":
            return str(value).strip()
    raise DataAnomaly(f"heatmap feature #{order} has no tile id (props keys={sorted(props)})")


def _tile_centroid(geom: Any, props: dict) -> dict | None:
    centroid = geometry_centroid(geom)
    if centroid is not None:
        return centroid
    for key in ("centroid", "center", "centroid_coordinates"):
        c = props.get(key)
        if isinstance(c, dict):
            lat = _to_float(c.get("lat", c.get("latitude")))
            lon = _to_float(c.get("lon", c.get("lng", c.get("longitude"))))
            if lat is not None and lon is not None:
                return {"lat": lat, "lon": lon}
    return None


def parse_snapshot_heatmap(result: Any) -> tuple[list[dict], dict]:
    """Parse TCM snapshot tiles. Returns (rows, diagnostics)."""
    feats = _find_feature_list(result, "heatmap_snapshot")
    if not feats:
        raise DataAnomaly("heatmap_snapshot returned zero tiles")
    rows: list[dict] = []
    key_counts: Counter[str] = Counter()
    for order, ft in enumerate(feats):
        if not isinstance(ft, dict):
            raise DataAnomaly(f"heatmap_snapshot feature #{order} is not an object")
        props = ft.get("properties") if isinstance(ft.get("properties"), dict) else {}
        temp_key = next((k for k in TEMPERATURE_KEYS if _is_number(props.get(k))), None)
        if temp_key is None:
            raise DataAnomaly(
                f"heatmap_snapshot tile #{order} has no numeric temperature property (keys={sorted(props)})"
            )
        key_counts[temp_key] += 1
        geom = ft.get("geometry")
        centroid = _tile_centroid(geom, props)
        if centroid is None:
            raise DataAnomaly(f"heatmap_snapshot tile #{order} has no usable geometry/centroid")
        rows.append(
            {
                "tile_id": _tile_id_from(ft, order),
                "geometry": geom,
                "centroid": centroid,
                "temp_raw": float(props[temp_key]),
                "order": order,
            }
        )
    diag = {"temperature_property": dict(key_counts)}
    return rows, diag


def _exceedance_units(result: Any) -> Any:
    if isinstance(result, dict):
        md = result.get("map_data")
        if isinstance(md, dict) and isinstance(md.get("metadata"), dict):
            if md["metadata"].get("units") is not None:
                return md["metadata"].get("units")
        sd = result.get("stats_data")
        if isinstance(sd, dict) and sd.get("units") is not None:
            return sd.get("units")
    return None


def parse_exceedance_heatmap(result: Any) -> tuple[list[dict], dict]:
    """Parse Exceedance tiles (hours strictly above the threshold). Returns (rows, diagnostics)."""
    feats = _find_feature_list(result, "heatmap_exceedance")
    if not feats:
        raise DataAnomaly("heatmap_exceedance returned zero tiles")
    units = _exceedance_units(result)
    if units is not None and str(units).strip().lower() not in EXCEEDANCE_UNIT_OK:
        raise DataAnomaly(f"heatmap_exceedance units {units!r} are not hours; cannot derive exceedance_hours")
    rows: list[dict] = []
    key_counts: Counter[str] = Counter()
    for order, ft in enumerate(feats):
        if not isinstance(ft, dict):
            raise DataAnomaly(f"heatmap_exceedance feature #{order} is not an object")
        props = ft.get("properties") if isinstance(ft.get("properties"), dict) else {}
        value_key = next((k for k in EXCEEDANCE_VALUE_KEYS if _is_number(props.get(k))), None)
        if value_key is None:
            raise DataAnomaly(
                f"heatmap_exceedance tile #{order} has no numeric value property (keys={sorted(props)})"
            )
        key_counts[value_key] += 1
        geom = ft.get("geometry")
        centroid = _tile_centroid(geom, props)
        if centroid is None:
            raise DataAnomaly(f"heatmap_exceedance tile #{order} has no usable geometry/centroid")
        rows.append(
            {
                "tile_id": _tile_id_from(ft, order),
                "geometry": geom,
                "centroid": centroid,
                "value_raw": float(props[value_key]),
                "order": order,
            }
        )
    diag = {"units": units, "value_property": dict(key_counts)}
    return rows, diag


# ---------------------------------------------------------------------------
# Heat Severity Score, bands, zones
# ---------------------------------------------------------------------------
def average_rank_percentiles(values: list[float]) -> list[float]:
    """Average-rank percentile ranks on 0-100: 100*(avg_rank-1)/(n-1); n==1 -> 50."""
    n = len(values)
    if n == 0:
        return []
    if n == 1:
        return [50.0]
    arr = np.asarray(values, dtype=float)
    sorted_arr = np.sort(arr)
    left = np.searchsorted(sorted_arr, arr, side="left")
    right = np.searchsorted(sorted_arr, arr, side="right")
    avg_rank = left + (right - left + 1) / 2.0  # 1-based average rank, ties share it
    return [float(100.0 * (r - 1.0) / (n - 1.0)) for r in avg_rank]


def severity_band(score: float) -> str:
    if score < 25.0:
        return "Low"
    if score < 50.0:
        return "Moderate"
    if score < 75.0:
        return "High"
    return "Extreme"


def assign_zones(temp_values: list[float], exc_values: list[float]) -> tuple[list[int], dict[int, tuple[int, str]], list[dict], dict]:
    """StandardScaler + KMeans(k=4) with deterministic centroid-based labels.

    Returns (cluster_index_per_row, cluster->(zone_id, label), cluster_stats, diag).
    """
    n = len(temp_values)
    if n < 4:
        raise DataAnomaly(f"Heat Zones need at least 4 tiles for k=4, got {n}")
    X = np.column_stack([np.asarray(temp_values, dtype=float), np.asarray(exc_values, dtype=float)])
    scaler = StandardScaler().fit(X)
    Xs = scaler.transform(X)
    with warnings.catch_warnings():
        # Duplicate feature rows (all tiles tied) legitimately collapse the clusters.
        warnings.simplefilter("ignore")
        km = KMeans(n_clusters=4, random_state=42, n_init=10).fit(Xs)
    labels = [int(v) for v in km.labels_]
    raw_centers = scaler.inverse_transform(km.cluster_centers_)
    stats: list[dict] = []
    for c in range(4):
        members = X[np.asarray(labels) == c]
        if len(members) > 0:
            mean_temp = float(members[:, 0].mean())
            mean_exc = float(members[:, 1].mean())
            source = "member_tiles"
        else:
            # Empty cluster: fall back to the KMeans centre mapped back to raw units.
            mean_temp = float(raw_centers[c, 0])
            mean_exc = float(raw_centers[c, 1])
            source = "kmeans_center"
        stats.append(
            {"cluster": c, "mean_temp": mean_temp, "mean_exc": mean_exc, "tile_count": int(len(members)), "source": source}
        )

    # Rank clusters by raw centroid Snapshot temperature (desc); ties -> lower cluster index.
    by_temp = sorted(stats, key=lambda s: (-s["mean_temp"], s["cluster"]))
    hot_pair, cool_pair = by_temp[:2], by_temp[2:]
    assignment: dict[int, tuple[int, str]] = {}
    for pair, offset in ((hot_pair, 0), (cool_pair, 2)):
        # Within each pair the higher centroid Exceedance is Persistent, lower is Brief.
        ordered = sorted(pair, key=lambda s: (-s["mean_exc"], s["cluster"]))
        assignment[ordered[0]["cluster"]] = (offset + 0, ZONE_LABELS[offset + 0])  # Persistent
        assignment[ordered[1]["cluster"]] = (offset + 1, ZONE_LABELS[offset + 1])  # Brief
    diag = {
        "distinct_clusters": len(set(labels)),
        "distinct_points": int(np.unique(X, axis=0).shape[0]),
        "centroid_stats": stats,
        "cluster_to_zone": {str(k): {"zone_id": v[0], "label": v[1]} for k, v in sorted(assignment.items())},
    }
    return labels, assignment, stats, diag


def build_tile_layer(snapshot_result: Any, exceedance_result: Any) -> dict:
    """Join both heatmaps, score every tile and assign Heat Zones. Returns a dict with tiles/zones/diagnostics."""
    snap_rows, snap_diag = parse_snapshot_heatmap(snapshot_result)
    exc_rows, exc_diag = parse_exceedance_heatmap(exceedance_result)

    snap_by: dict[str, dict] = {}
    for r in snap_rows:
        if r["tile_id"] in snap_by:
            raise DataAnomaly(f"duplicate tile id {r['tile_id']!r} in heatmap_snapshot")
        snap_by[r["tile_id"]] = r
    exc_by: dict[str, dict] = {}
    for r in exc_rows:
        if r["tile_id"] in exc_by:
            raise DataAnomaly(f"duplicate tile id {r['tile_id']!r} in heatmap_exceedance")
        exc_by[r["tile_id"]] = r
    missing_exc = sorted(set(snap_by) - set(exc_by), key=tile_sort_key)
    missing_snap = sorted(set(exc_by) - set(snap_by), key=tile_sort_key)
    if missing_exc or missing_snap:
        raise DataAnomaly(
            f"snapshot and exceedance tile sets differ: {len(missing_exc)} snapshot tiles lack exceedance "
            f"(e.g. {missing_exc[:5]}), {len(missing_snap)} exceedance tiles lack snapshot (e.g. {missing_snap[:5]})"
        )

    ids = sorted(snap_by, key=tile_sort_key)
    n = len(ids)
    temps = [round(snap_by[i]["temp_raw"], 2) for i in ids]
    excs = [round(exc_by[i]["value_raw"], 2) for i in ids]
    pct_temp = average_rank_percentiles(temps)
    pct_exc = average_rank_percentiles(excs)
    scores = [round((a + b) / 2.0, 1) for a, b in zip(pct_temp, pct_exc)]
    bands = [severity_band(s) for s in scores]
    cluster_labels, assignment, _stats, zone_diag = assign_zones(temps, excs)

    tiles: list[dict] = []
    for i, tid in enumerate(ids):
        srow = snap_by[tid]
        zone_id, zone_label = assignment[cluster_labels[i]]
        centroid = {"lat": round(srow["centroid"]["lat"], 6), "lon": round(srow["centroid"]["lon"], 6)}
        geom = copy.deepcopy(srow["geometry"]) if srow["geometry"] else None
        if geom is not None:
            geom = {"type": geom.get("type"), "coordinates": _round_coords(geom.get("coordinates"), 6)}
        tiles.append(
            {
                "id": tid,
                "centroid": centroid,
                "geometry": geom,
                "snapshot_temp_c": temps[i],
                "exceedance_hours": excs[i],
                "severity_score": scores[i],
                "severity_band": bands[i],
                "zone_id": zone_id,
                "zone_label": zone_label,
            }
        )

    zones: list[dict] = []
    for zone_id, label in enumerate(ZONE_LABELS):
        members = [t for t in tiles if t["zone_id"] == zone_id]
        if members:
            zones.append(
                {
                    "id": zone_id,
                    "label": label,
                    "tile_count": len(members),
                    "mean_severity_score": round(sum(t["severity_score"] for t in members) / len(members), 2),
                    "mean_snapshot_temp_c": round(sum(t["snapshot_temp_c"] for t in members) / len(members), 2),
                    "mean_exceedance_hours": round(sum(t["exceedance_hours"] for t in members) / len(members), 2),
                    "min_severity_score": min(t["severity_score"] for t in members),
                    "max_severity_score": max(t["severity_score"] for t in members),
                }
            )
        else:
            zones.append(
                {
                    "id": zone_id,
                    "label": label,
                    "tile_count": 0,
                    "mean_severity_score": None,
                    "mean_snapshot_temp_c": None,
                    "mean_exceedance_hours": None,
                    "min_severity_score": None,
                    "max_severity_score": None,
                }
            )

    zone_counts = {str(z["id"]): z["tile_count"] for z in zones}
    bands_count = dict(Counter(bands))
    diagnostics = {
        "n_tiles": n,
        "snapshot": snap_diag,
        "exceedance": exc_diag,
        "snapshot_temp_c": {"min": min(temps), "max": max(temps), "distinct": len(set(temps))},
        "exceedance_hours": {"min": min(excs), "max": max(excs), "distinct": len(set(excs))},
        "severity_score": {"min": min(scores), "max": max(scores), "distinct": len(set(scores))},
        "bands": bands_count,
        "zones": zone_counts,
        "zone_diag": zone_diag,
        "collapsed": len(set(temps)) <= 1 and len(set(excs)) <= 1,
        "tile_area_km2": round(sum(geometry_area_m2(snap_by[i]["geometry"]) for i in ids) / 1e6, 3),
    }
    return {"tiles": tiles, "zones": zones, "diagnostics": diagnostics}


def pick_anchor_tile(tiles: list[dict]) -> dict:
    """Highest severity_score; tie-break lowest tile id."""
    return min(tiles, key=lambda t: (-t["severity_score"], tile_sort_key(t["id"])))


def locate_site_tile(site: dict, tiles: list[dict]) -> dict:
    """Containing tile by point-in-polygon; fallback nearest tile centroid."""
    lon = float(site["coordinates"]["lon"])
    lat = float(site["coordinates"]["lat"])
    hits = [t for t in tiles if point_in_geometry(lon, lat, t["geometry"])]
    if hits:
        hits.sort(key=lambda t: tile_sort_key(t["id"]))
        return {"tile_id": hits[0]["id"], "method": "point_in_polygon", "distance_m": 0.0, "candidates": [h["id"] for h in hits]}
    best = None
    for t in tiles:
        d = distance_m(lon, lat, t["centroid"]["lon"], t["centroid"]["lat"])
        cand = (d, tile_sort_key(t["id"]), t["id"])
        if best is None or cand[:2] < best[:2]:
            best = cand
    assert best is not None
    return {"tile_id": best[2], "method": "nearest_centroid", "distance_m": round(best[0], 1), "candidates": []}


# ---------------------------------------------------------------------------
# Env params parsing
# ---------------------------------------------------------------------------
def _unwrap(v: Any) -> Any:
    if isinstance(v, dict):
        for k in ("value", "val", "idx", "index"):
            if k in v:
                return _unwrap(v[k])
        return None
    return v


def _param_series(params: dict, keys: tuple[str, ...]) -> Any:
    """Return the raw series/scalar for the first matching parameter key."""
    for k in keys:
        if k in params and params[k] is not None:
            return params[k]
    return None


def _param_at(series: Any, idx: int) -> Any:
    if isinstance(series, list):
        if 0 <= idx < len(series):
            return _unwrap(series[idx])
        return None
    if series is None:
        return None
    return _unwrap(series)  # scalar applies to every timestamp


def _local_hour_minute(ts: Any, tz_offset_hours: float | None) -> tuple[int, int] | None:
    s = str(ts).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00").replace("z", "+00:00"))
    except ValueError:
        m = re.search(r"[T ](\d{1,2}):(\d{2})", s)
        if not m:
            return None
        return int(m.group(1)), int(m.group(2))
    if dt.tzinfo is not None:
        if tz_offset_hours is not None:
            dt = dt.astimezone(timezone(timedelta(hours=float(tz_offset_hours))))
        return dt.hour, dt.minute
    return dt.hour, dt.minute


def pick_local_time_index(timestamps: list, hour: int, minute: int, tz_offset_hours: float | None) -> tuple[int, str]:
    """Index of the array entry whose timestamp is ``hour:minute`` local. Returns (index, note)."""
    if not isinstance(timestamps, list) or not timestamps:
        raise DataAnomaly("env_params metadata.timestamps is missing or empty")
    parsed: list[tuple[int, int] | None] = [_local_hour_minute(ts, tz_offset_hours) for ts in timestamps]
    exact = [i for i, hm in enumerate(parsed) if hm == (hour, minute)]
    if exact:
        return exact[0], "exact"
    # No exact match: choose the closest local time on a 24h clock rather than failing.
    def _diff(hm: tuple[int, int] | None) -> float:
        if hm is None:
            return 1e9
        d = abs((hm[0] * 60 + hm[1]) - (hour * 60 + minute))
        return float(min(d, 1440 - d))

    best = min(range(len(parsed)), key=lambda i: (_diff(parsed[i]), i))
    return best, f"nearest_to_{hour:02d}:{minute:02d}"


def _format_gmt_offset(offset_hours: Any) -> str | None:
    f = _to_float(offset_hours)
    if f is None:
        return None
    sign = "+" if f >= 0 else "-"
    a = abs(f)
    if abs(a - round(a)) < 1e-9:
        return f"GMT{sign}{int(round(a))}"
    h = int(a)
    m = int(round((a - h) * 60))
    return f"GMT{sign}{h}:{m:02d}"


def _round_value(v: Any, ndigits: int = 2) -> Any:
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    f = _to_float(v)
    if f is not None:
        return round(f, ndigits)
    return v


def parse_env_params(result: Any, site_id: str, anchor_temperature_c: float, target_hour: int = 14) -> tuple[dict, dict]:
    """Read the 14:00 local env_params entry. Returns (env dict for bundle, diagnostics)."""
    if not isinstance(result, dict):
        raise DataAnomaly(f"env_params {site_id}: unexpected result type {type(result).__name__}")
    metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
    locations = result.get("locations")
    if not isinstance(locations, list) or not locations or not isinstance(locations[0], dict):
        raise DataAnomaly(f"env_params {site_id}: result.locations is empty")
    loc = locations[0]
    params = loc.get("parameters") if isinstance(loc.get("parameters"), dict) else {}
    tz_offset = metadata.get("timezone_offset_hours")
    timestamps = metadata.get("timestamps") or []
    idx, pick_note = pick_local_time_index(timestamps, target_hour, 0, tz_offset)

    apparent = _param_at(_param_series(params, ("apparent_temperature_celsius", "apparent_temperature")), idx)
    wet_bulb = _param_at(
        _param_series(params, ("wet_bulb_temperature_celsius", "wet_bulb_temperature", "wet_bulb_temperature_fahrenheit")),
        idx,
    )
    humidity = _param_at(_param_series(params, ("relative_humidity_percent", "relative_humidity")), idx)

    aqi_series = _param_series(params, ("air_quality:idx", "air_quality_idx", "air_quality"))
    if isinstance(aqi_series, dict) and aqi_series.get("idx") is not None:
        aqi_series = aqi_series.get("idx")
    aqi = _param_at(aqi_series, idx)

    ghi_series = None
    solar = loc.get("solar_irradiance")
    if isinstance(solar, dict):
        clear = solar.get("clear_sky")
        if isinstance(clear, dict) and clear.get("ghi") is not None:
            ghi_series = clear.get("ghi")
    if ghi_series is None:
        ghi_series = _param_series(params, ("solar_irradiance_ghi", "ghi", "global_horizontal_irradiance"))
    ghi = _param_at(ghi_series, idx)

    elevation_raw = loc.get("elevation", loc.get("elevation_m"))
    if isinstance(elevation_raw, dict):
        elevation_raw = _unwrap(elevation_raw)

    timezone_label = _format_gmt_offset(tz_offset) or metadata.get("timezone") or None

    env = {
        "anchor_temperature_c": _round_value(anchor_temperature_c, 2),
        "apparent_temperature_c": _round_value(apparent, 2),
        "wet_bulb_temperature_c": _round_value(wet_bulb, 2),
        "relative_humidity_percent": _round_value(humidity, 2),
        "air_quality_idx": _round_value(aqi, 2),
        "solar_irradiance_ghi_w_m2": _round_value(ghi, 2),
        "elevation_m": _round_value(elevation_raw, 2),
        "timezone": timezone_label,
    }
    diag = {
        "site_id": site_id,
        "timestamps": timestamps,
        "picked_index": idx,
        "pick_note": pick_note,
        "timezone_metadata": metadata.get("timezone"),
        "timezone_offset_hours": tz_offset,
        "parameter_keys": sorted(params.keys()),
        "location_temperature": loc.get("temperature"),
    }
    return env, diag


# ---------------------------------------------------------------------------
# Satellite parsing
# ---------------------------------------------------------------------------
def _b64_payload(value: Any) -> str | None:
    if isinstance(value, str):
        s = value.strip()
    elif isinstance(value, list):
        parts = [p.strip() for p in value if isinstance(p, str) and p.strip()]
        if not parts:
            return None
        s = "".join(parts)
    else:
        return None
    if s.startswith("data:") and "," in s:
        s = s.split(",", 1)[1]
    return re.sub(r"\s+", "", s) or None


def _b64decode(s: str) -> bytes:
    pad = (-len(s)) % 4
    try:
        return base64.b64decode(s + "=" * pad, validate=False)
    except Exception as exc:
        raise DataAnomaly(f"satellite image base64 could not be decoded: {exc}") from None


def image_extension(raw: bytes) -> str | None:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpg"
    return None


def parse_segments(segmentation: dict, site_id: str) -> dict[str, float]:
    """Return raw segment label -> percentage (normalised to percent units if given as fractions)."""
    segs = segmentation.get("segments")
    legend = segmentation.get("image_legend")
    out: dict[str, float] = {}
    if isinstance(segs, dict) and segs:
        numeric_keys = all(re.fullmatch(r"\d+", str(k).strip()) for k in segs)
        for k, v in segs.items():
            label = str(k).strip()
            if numeric_keys and isinstance(legend, dict):
                mapped = legend.get(str(k))
                if mapped is None and str(k).isdigit():
                    mapped = legend.get(int(k))
                if isinstance(mapped, str) and mapped.strip():
                    label = mapped.strip()
                elif isinstance(mapped, dict):
                    name = mapped.get("label") or mapped.get("name")
                    if isinstance(name, str) and name.strip():
                        label = name.strip()
            if isinstance(v, dict):
                v = _unwrap(v)
            num = _to_float(v)
            if num is None:
                continue
            out[label] = out.get(label, 0.0) + num
    elif isinstance(segs, list):
        for item in segs:
            if not isinstance(item, dict):
                continue
            label = item.get("label") or item.get("class") or item.get("name") or item.get("label_name")
            num = _to_float(_unwrap(item.get("value", item.get("percent", item.get("percentage")))))
            if isinstance(label, str) and label.strip() and num is not None:
                out[label.strip()] = out.get(label.strip(), 0.0) + num
    if not out:
        raise DataAnomaly(f"satellite {site_id}: segmentation.segments is empty or unreadable")
    total = sum(out.values())
    if total <= 0:
        raise DataAnomaly(f"satellite {site_id}: segmentation.segments sums to {total}")
    if total <= 1.5 and max(out.values()) <= 1.0:
        out = {k: v * 100.0 for k, v in out.items()}  # fractions -> percent
    return out


def compute_buckets(segments_pct: dict[str, float]) -> dict[str, float]:
    """Bucket contract land-cover classes into impervious/vegetation/bare/water/other percentages."""
    acc = {"impervious_pct": 0.0, "vegetation_pct": 0.0, "bare_pct": 0.0, "water_pct": 0.0, "other_pct": 0.0}
    for label, pct in segments_pct.items():
        key = " ".join(str(label).strip().lower().split())
        bucket = spec.BUCKET_LABELS.get(key, "other")
        acc[f"{bucket}_pct"] += float(pct)
    total = sum(acc.values())
    rounded = {k: round(v, 1) for k, v in acc.items()}
    if abs(total - 100.0) <= 2.0:
        residual = round(100.0 - sum(rounded.values()), 1)
        if residual != 0.0:
            # Absorb the 0.1-level rounding residual in the bucket whose rounding
            # was furthest off in the needed direction, so the displayed buckets
            # sum to exactly 100.0 with minimal distortion.
            errors = {k: rounded[k] - acc[k] for k in acc}
            if residual < 0:
                target = max(errors, key=lambda k: (errors[k], rounded[k], k))
            else:
                target = min(errors, key=lambda k: (errors[k], -rounded[k], k))
            rounded[target] = round(rounded[target] + residual, 1)
    order = ("impervious_pct", "vegetation_pct", "bare_pct", "water_pct", "other_pct")
    return {k: rounded[k] for k in order}


def parse_satellite(result: Any, site_id: str) -> dict:
    """Decode the satellite result. Returns image bytes + land_cover block pieces."""
    if not isinstance(result, dict):
        raise DataAnomaly(f"satellite {site_id}: unexpected result type {type(result).__name__}")
    b64 = _b64_payload(result.get("original_image"))
    if b64 is None:
        b64 = _b64_payload(result.get("orignal_image"))
    if b64 is None:
        b64 = _b64_payload(result.get("image"))
    if b64 is None:
        raise DataAnomaly(f"satellite {site_id}: no original_image / orignal_image in result (keys={sorted(result)})")
    raw = _b64decode(b64)
    ext = image_extension(raw)
    if ext is None:
        raise DataAnomaly(f"satellite {site_id}: original image is neither PNG nor JPEG (magic={raw[:8]!r})")
    segmentation = result.get("segmentation") if isinstance(result.get("segmentation"), dict) else {}
    seg_pct = parse_segments(segmentation, site_id)
    segments = {label: round(pct, 2) for label, pct in seg_pct.items()}
    buckets = compute_buckets(seg_pct)
    image_date = result.get("image_date")
    image_year = result.get("image_year")
    if image_year is None and isinstance(image_date, str) and re.match(r"^\d{4}", image_date):
        image_year = int(image_date[:4])
    land_cover = {
        "image_url": f"{spec.SATELLITE_PUBLIC_URL_PREFIX}/{site_id}.{ext}",
        "image_year": image_year,
        "image_date": image_date if image_date is not None else None,
        "segments": segments,
        "buckets": buckets,
    }
    diag = {
        "site_id": site_id,
        "image_ext": ext,
        "image_bytes": len(raw),
        "image_sha256": hashlib.sha256(raw).hexdigest(),
        "image_dimensions": segmentation.get("image_dimensions"),
        "image_year": image_year,
        "image_date": image_date,
        "imagery_date_status": result.get("imagery_date_status"),
        "imagery_source": result.get("imagery_source"),
        "segment_sum_pct": round(sum(seg_pct.values()), 2),
        "label_configuration": "numeric_ids_with_legend"
        if isinstance(segmentation.get("segments"), dict)
        and segmentation.get("segments")
        and all(re.fullmatch(r"\d+", str(k).strip()) for k in segmentation["segments"])
        else "direct_labels",
    }
    return {"ext": ext, "image_bytes": raw, "land_cover": land_cover, "diagnostics": diag}


# ---------------------------------------------------------------------------
# Bundle assembly
# ---------------------------------------------------------------------------
def anchor_temperature_f(snapshot_temp_c: float) -> float:
    return round(snapshot_temp_c * 9.0 / 5.0 + 32.0, 1)


# ---------------------------------------------------------------------------
# Bundle assembly
# ---------------------------------------------------------------------------
def build_bundle(
    *,
    generated_at: str,
    observations: list[dict],
    site_locations_by_date: dict[str, dict[str, dict]],
    env_by_site: dict[str, dict],
    land_cover_by_site: dict[str, dict | None],
    heat_intelligence: dict | None,
    provenance: dict,
    credits_spent: int,
    extra_limitations: list[str] | None = None,
) -> dict:
    """Assemble the schema v2.0 bundle.

    ``observations`` is a list of ``{"study_date": str, "tile_layer": dict}``
    entries (one per Study Date). Top-level ``tiles`` and ``zones`` mirror the
    primary (2025-09-20) observation exactly.
    """
    ordered = sorted(observations, key=lambda o: str(o["study_date"]))
    dates = [o["study_date"] for o in ordered]
    if dates != list(spec.STUDY_DATES):
        raise DataAnomaly(f"observations must cover {spec.STUDY_DATES} in ascending order, got {dates}")

    obs_out: list[dict] = []
    for o in ordered:
        date = o["study_date"]
        layer = o["tile_layer"]
        obs_out.append(
            {
                "study_date": date,
                "label": spec.STUDY_DATE_LABELS[date],
                "tiles": copy.deepcopy(layer["tiles"]),
                "zones": copy.deepcopy(layer["zones"]),
            }
        )
    primary_obs = next(o for o in obs_out if o["study_date"] == spec.STUDY_DATE)
    tiles_by_date = {o["study_date"]: {t["id"]: t for t in o["tiles"]} for o in obs_out}

    sites_out: list[dict] = []
    for s in spec.SITES:
        by_date: dict[str, dict] = {}
        for date in spec.STUDY_DATES:
            loc = site_locations_by_date[date][s["id"]]
            t = tiles_by_date[date][loc["tile_id"]]
            by_date[date] = {
                "tile_id": t["id"],
                "snapshot_temp_c": t["snapshot_temp_c"],
                "exceedance_hours": t["exceedance_hours"],
                "severity_score": t["severity_score"],
                "severity_band": t["severity_band"],
                "zone_id": t["zone_id"],
                "zone_label": t["zone_label"],
            }
        p = by_date[spec.STUDY_DATE]
        sites_out.append(
            {
                "id": s["id"],
                "name": s["name"],
                "role": s["role"],
                "role_label": s["role_label"],
                "address": s["address"],
                "coordinates": {"lat": s["coordinates"]["lat"], "lon": s["coordinates"]["lon"]},
                "tile_id": p["tile_id"],
                "severity_score": p["severity_score"],
                "severity_band": p["severity_band"],
                "zone_id": p["zone_id"],
                "zone_label": p["zone_label"],
                "snapshot_temp_c": p["snapshot_temp_c"],
                "exceedance_hours": p["exceedance_hours"],
                "env": copy.deepcopy(env_by_site[s["id"]]),
                "land_cover": copy.deepcopy(land_cover_by_site.get(s["id"])),
                "by_date": by_date,
            }
        )

    limitations = list(spec.LIMITATIONS)
    for extra in extra_limitations or []:
        if extra and extra not in limitations:
            limitations.append(extra)

    meta = {
        "product": "Heat Brief PHX",
        "schema_version": spec.SCHEMA_VERSION,
        "generated_at": generated_at,
        "methodology_version": spec.METHODOLOGY_VERSION,
        "study_date": spec.STUDY_DATE,
        "available_dates": list(spec.STUDY_DATES),
        "timezone": spec.TIMEZONE,
        "timezone_label": spec.TIMEZONE_LABEL,
        "snapshot_time_local": spec.SNAPSHOT_TIME_LOCAL,
        "exceedance_threshold_c": spec.EXCEEDANCE_THRESHOLD_C,
        "exceedance_direction": spec.EXCEEDANCE_DIRECTION,
        "credits_spent": credits_spent,
        "prior_credits_spent": spec.PRIOR_CREDITS_SPENT,
        "total_credits_spent": credits_spent + spec.PRIOR_CREDITS_SPENT,
        "aoi": copy.deepcopy(spec.AOI),
        "links": {
            "json_brief": "/data/heat-brief-phx.json",
            "pdf_brief": "/downloads/heat-brief-phx.pdf",
            "heat_intelligence_report": spec.REPORT_PUBLIC_URL,
        },
        "provenance": copy.deepcopy(provenance),
        "citations": copy.deepcopy(spec.CITATIONS),
        "limitations": limitations,
    }

    if heat_intelligence is not None:
        anchor = heat_intelligence["anchor"]
        hi_block = {
            "title": spec.HEAT_INTELLIGENCE_TITLE,
            "anchor_tile_id": anchor["tile_id"],
            "anchor_coordinates": {"lat": anchor["lat"], "lon": anchor["lon"]},
            "anchor_snapshot_temp_f": anchor["temp_f"],
            "analyses": list(spec.HEAT_INTELLIGENCE_ANALYSES),
            "pdf_url": spec.REPORT_PUBLIC_URL,
            "summary": heat_intelligence["summary"],
        }
    else:
        hi_block = None

    return {
        "meta": meta,
        "observations": obs_out,
        "tiles": copy.deepcopy(primary_obs["tiles"]),
        "zones": copy.deepcopy(primary_obs["zones"]),
        "sites": sites_out,
        "reference_points": copy.deepcopy(spec.REFERENCE_POINTS),
        "heat_intelligence": hi_block,
        "methodology": copy.deepcopy(spec.METHODOLOGY),
    }


def dynamic_limitations(
    observations: list[dict],
    site_locations_by_date: dict[str, dict[str, dict]],
    satellite_failures: dict[str, str] | None = None,
    land_cover_by_site: dict[str, dict | None] | None = None,
) -> list[str]:
    """Factual, data-derived caveats about this specific run (appended to meta.limitations)."""
    out: list[str] = []
    names = {s["id"]: s["name"] for s in spec.SITES}
    for obs in observations:
        date = obs["study_date"]
        tile_layer = obs["tile_layer"]
        tiles = tile_layer["tiles"]
        diag = tile_layer["diagnostics"]
        n = len(tiles)
        if diag.get("collapsed"):
            temp_vals = sorted({t["snapshot_temp_c"] for t in tiles})
            exc_vals = sorted({t["exceedance_hours"] for t in tiles})
            scores = sorted({t["severity_score"] for t in tiles})
            bands = sorted({t["severity_band"] for t in tiles})
            populated = [z for z in tile_layer["zones"] if z["tile_count"] > 0]
            pop_desc = ", ".join(f"zone {z['id']} \u201c{z['label']}\u201d" for z in populated)
            out.append(
                f"Data coverage ({date}): the FortyGuard heatmaps returned a single catalog-cell value on every tile "
                f"(Snapshot {', '.join(f'{v:g} \u00b0C' for v in temp_vals)}; Exceedance "
                f"{', '.join(f'{v:g} h' for v in exc_vals)}), so every tile has Heat Severity Score "
                f"{', '.join(f'{v:g}' for v in scores)} ({'/'.join(bands)}) and only {len(populated)} of 4 Heat Zones "
                f"({pop_desc}) contain tiles; the remaining zones have tile_count 0 and null summaries. "
                f"Tile-to-tile heat differences are not resolved for this Study Date ({date})."
            )
        locs = site_locations_by_date.get(date, {})
        fallback_sites = [(sid, loc) for sid, loc in locs.items() if loc.get("method") != "point_in_polygon"]
        coverage_short = float(diag.get("tile_area_km2") or 0.0) < 0.95 * spec.AOI["approximate_area_km2"]
        if fallback_sites or coverage_short:
            parts = [
                f"{names.get(sid, sid)} (nearest tile {loc['tile_id']} centroid, ~{loc['distance_m']:.0f} m away)"
                for sid, loc in fallback_sites
            ]
            msg = (
                f"Data coverage ({date}): the heatmap returned {n} tiles covering about {diag['tile_area_km2']:g} km\u00b2 "
                f"of the AOI's ~{spec.AOI['approximate_area_km2']:g} km\u00b2"
            )
            if fallback_sites:
                if len(parts) == 1:
                    who = (
                        f"{parts[0]} lies outside tile coverage on this Study Date, so its Site heat values come "
                        "from the nearest tile centroid"
                    )
                else:
                    who = (
                        "; ".join(parts)
                        + " lie outside tile coverage on this Study Date, so their Site heat values come from the "
                        "nearest tile centroid"
                    )
                msg += f". {who} (methodology fallback) and may not reflect conditions at the Site itself."
            else:
                msg += "; all three Sites fall inside returned tiles, and the returned tiles do not fill the full rectangle."
            out.append(msg)
    if satellite_failures:
        for sid, reason in satellite_failures.items():
            out.append(
                f"Data coverage: the satellite request for {names.get(sid, sid)} did not complete ({reason}); "
                "its land_cover is null and no satellite image is available for that Site."
            )
    if land_cover_by_site:
        for s in spec.SITES:
            lc = land_cover_by_site.get(s["id"])
            if not isinstance(lc, dict):
                continue
            segs = lc.get("segments") if isinstance(lc.get("segments"), dict) else {}
            unknown = []
            for label, pct in segs.items():
                key = " ".join(str(label).strip().lower().split())
                if key not in spec.BUCKET_LABELS:
                    unknown.append((str(label), pct))
            if unknown:
                parts = ", ".join(f"\u201c{label}\u201d ({float(pct):g}%)" for label, pct in unknown)
                other_pct = (lc.get("buckets") or {}).get("other_pct")
                out.append(
                    f"Land cover: for {s['name']} the satellite segmentation returned open-vocabulary labels outside "
                    f"the fixed bucket classes: {parts}; per the bucket rules these are counted in other_pct"
                    + (f", which is {other_pct:g}% for this Site." if isinstance(other_pct, (int, float)) else ".")
                )
    return out


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
LEGACY_TOKENS = ("central city south", "bethune", "henson", "buckeye", "transit", "why_this_aoi")
ENV_KEYS = [
    "anchor_temperature_c",
    "apparent_temperature_c",
    "wet_bulb_temperature_c",
    "relative_humidity_percent",
    "air_quality_idx",
    "solar_irradiance_ghi_w_m2",
    "elevation_m",
    "timezone",
]
ENV_NUMERIC_KEYS = [
    "anchor_temperature_c",
    "apparent_temperature_c",
    "wet_bulb_temperature_c",
    "relative_humidity_percent",
    "air_quality_idx",
    "solar_irradiance_ghi_w_m2",
    "elevation_m",
]
TILE_METRIC_KEYS = (
    "snapshot_temp_c",
    "exceedance_hours",
    "severity_score",
    "severity_band",
    "zone_id",
    "zone_label",
)


def _check_finite(obj: Any, path: str, issues: list[str]) -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            issues.append(f"{path}: non-finite number {obj!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _check_finite(v, f"{path}.{k}", issues)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _check_finite(v, f"{path}[{i}]", issues)


def _validate_tile_layer(tiles: Any, zones: Any, date: str, issues: list[str]) -> None:
    bands_ok = {"Low", "Moderate", "High", "Extreme"}
    bounds = spec.AOI["bounds"]
    tol = 0.005
    if not isinstance(tiles, list) or not tiles:
        issues.append(f"observation {date}: tiles is empty")
        tiles = []
    tile_ids: set = set()
    for t in tiles:
        if not isinstance(t, dict):
            issues.append(f"observation {date}: tile entry is not an object")
            continue
        tid = t.get("id")
        for k in ("id", "centroid", "geometry", "snapshot_temp_c", "exceedance_hours", "severity_score", "severity_band", "zone_id", "zone_label"):
            if k not in t:
                issues.append(f"observation {date} tile {tid} missing {k!r}")
                break
        if tid in tile_ids:
            issues.append(f"observation {date} duplicate tile id {tid!r}")
        tile_ids.add(tid)
        if t.get("severity_band") not in bands_ok:
            issues.append(f"observation {date} tile {tid} invalid band {t.get('severity_band')!r}")
        zid = t.get("zone_id")
        if not isinstance(zid, int) or isinstance(zid, bool) or not (0 <= zid <= 3):
            issues.append(f"observation {date} tile {tid} invalid zone_id")
        elif t.get("zone_label") != ZONE_LABELS[zid]:
            issues.append(f"observation {date} tile {tid} zone_label does not match zone_id")
        c = t.get("centroid") or {}
        lon, lat = c.get("lon"), c.get("lat")
        if not (isinstance(lon, (int, float)) and isinstance(lat, (int, float))):
            issues.append(f"observation {date} tile {tid} centroid malformed: {c}")
        elif not (bounds["west"] - tol <= lon <= bounds["east"] + tol and bounds["south"] - tol <= lat <= bounds["north"] + tol):
            issues.append(f"observation {date} tile {tid} centroid out of AOI bounds: {c}")
        for k in ("snapshot_temp_c", "exceedance_hours", "severity_score"):
            v = t.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(float(v)):
                issues.append(f"observation {date} tile {tid} {k} not numeric")
        sc = t.get("severity_score")
        if isinstance(sc, (int, float)) and not isinstance(sc, bool) and not (0.0 <= float(sc) <= 100.0):
            issues.append(f"observation {date} tile {tid} severity_score out of 0..100")

    if not isinstance(zones, list) or len(zones) != 4:
        issues.append(f"observation {date}: zones must have 4 entries")
        return
    for i, z in enumerate(zones):
        if not isinstance(z, dict):
            issues.append(f"observation {date}: zone #{i} is not an object")
            continue
        if z.get("id") != i or z.get("label") != ZONE_LABELS[i]:
            issues.append(f"observation {date}: zone #{i} id/label mismatch: {z.get('id')}/{z.get('label')}")
        for k in ("tile_count", "mean_severity_score", "mean_snapshot_temp_c", "mean_exceedance_hours", "min_severity_score", "max_severity_score"):
            if k not in z:
                issues.append(f"observation {date}: zone {i} missing {k!r}")
        tc = z.get("tile_count")
        if not isinstance(tc, int) or isinstance(tc, bool) or tc < 0:
            issues.append(f"observation {date}: zone {i} tile_count invalid: {tc!r}")
            continue
        summary_keys = ("mean_severity_score", "mean_snapshot_temp_c", "mean_exceedance_hours", "min_severity_score", "max_severity_score")
        if tc == 0:
            for k in summary_keys:
                if z.get(k) is not None:
                    issues.append(f"observation {date}: empty zone {i} must have null {k}")
        else:
            for k in summary_keys:
                v = z.get(k)
                if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(float(v)):
                    issues.append(f"observation {date}: populated zone {i} {k} not numeric")
    if sum(int(z.get("tile_count") or 0) for z in zones if isinstance(z, dict)) != len(tiles):
        issues.append(f"observation {date}: zone tile_count sum != tile count")


def validate_bundle(bundle: dict, root, *, expect_report: bool = True) -> list[str]:
    """Validate the bundle against docs/data-contract.md (schema v2.0). Returns problems (empty = OK)."""
    from pathlib import Path

    root = Path(root)
    issues: list[str] = []
    if not isinstance(bundle, dict):
        return ["bundle is not a JSON object"]

    try:
        import json

        json.dumps(bundle, allow_nan=False)
    except (TypeError, ValueError) as exc:
        issues.append(f"bundle is not strict JSON serialisable: {exc}")
    _check_finite(bundle, "bundle", issues)

    required_top = ["meta", "observations", "tiles", "zones", "sites", "reference_points", "heat_intelligence", "methodology"]
    for k in required_top:
        if k not in bundle:
            issues.append(f"missing top-level key {k!r}")
    if "context" in bundle:
        issues.append("legacy top-level key 'context' must not be present in schema v2.0")

    meta = bundle.get("meta") or {}
    for k in (
        "product",
        "schema_version",
        "generated_at",
        "methodology_version",
        "study_date",
        "available_dates",
        "timezone",
        "timezone_label",
        "snapshot_time_local",
        "exceedance_threshold_c",
        "exceedance_direction",
        "credits_spent",
        "prior_credits_spent",
        "total_credits_spent",
        "aoi",
        "links",
        "provenance",
        "citations",
        "limitations",
    ):
        if k not in meta:
            issues.append(f"meta missing {k!r}")
    if meta.get("product") != "Heat Brief PHX":
        issues.append("meta.product mismatch")
    if meta.get("schema_version") != "2.0":
        issues.append("meta.schema_version mismatch")
    if meta.get("methodology_version") != "2.0":
        issues.append("meta.methodology_version mismatch")
    if meta.get("study_date") != "2025-09-20":
        issues.append("meta.study_date mismatch")
    if meta.get("available_dates") != list(spec.STUDY_DATES):
        issues.append("meta.available_dates mismatch")
    if meta.get("timezone") != spec.TIMEZONE:
        issues.append("meta.timezone mismatch")
    if meta.get("timezone_label") != "MST (UTC\u22127)":
        issues.append("meta.timezone_label mismatch")
    if meta.get("snapshot_time_local") != "14:00":
        issues.append("meta.snapshot_time_local mismatch")
    if meta.get("exceedance_threshold_c") != 35 or meta.get("exceedance_direction") != "above":
        issues.append("exceedance threshold/direction mismatch")
    if meta.get("links") != {
        "json_brief": "/data/heat-brief-phx.json",
        "pdf_brief": "/downloads/heat-brief-phx.pdf",
        "heat_intelligence_report": "/downloads/fortyguard-heat-intelligence-report.pdf",
    }:
        issues.append("meta.links mismatch")
    if meta.get("citations") != []:
        issues.append("meta.citations must be [] in v2.0")
    if not isinstance(meta.get("prior_credits_spent"), int) or meta.get("prior_credits_spent") != spec.PRIOR_CREDITS_SPENT:
        issues.append("meta.prior_credits_spent mismatch")
    if isinstance(meta.get("credits_spent"), int) and isinstance(meta.get("prior_credits_spent"), int):
        if meta.get("total_credits_spent") != meta["credits_spent"] + meta["prior_credits_spent"]:
            issues.append("meta.total_credits_spent != credits_spent + prior_credits_spent")

    expected_aoi = spec.AOI
    aoi = meta.get("aoi") or {}
    if aoi.get("id") != expected_aoi["id"]:
        issues.append("meta.aoi.id mismatch")
    if aoi.get("name") != expected_aoi["name"] or aoi.get("place") != expected_aoi["place"]:
        issues.append("meta.aoi.name/place mismatch")
    if aoi.get("description") != expected_aoi["description"]:
        issues.append("meta.aoi.description mismatch")
    if aoi.get("bounds") != {"west": -112.1032, "east": -112.0008, "south": 33.42885, "north": 33.47899}:
        issues.append("meta.aoi.bounds mismatch")
    if aoi.get("center") != {"lat": 33.45392, "lon": -112.052}:
        issues.append("meta.aoi.center mismatch")
    if aoi.get("approximate_area_km2") != 52.9:
        issues.append("meta.aoi.approximate_area_km2 mismatch")
    if aoi.get("polygon") != expected_aoi["polygon"]:
        issues.append("meta.aoi.polygon mismatch")

    # --- provenance -------------------------------------------------------
    prov = meta.get("provenance") or {}
    total_credits = 0
    hm_prov = prov.get("heatmaps")
    if not isinstance(hm_prov, list) or len(hm_prov) != len(spec.STUDY_DATES):
        issues.append("provenance.heatmaps must have one entry per Study Date")
    else:
        if [e.get("study_date") for e in hm_prov if isinstance(e, dict)] != list(spec.STUDY_DATES):
            issues.append("provenance.heatmaps study_date order mismatch")
        for e in hm_prov:
            if not isinstance(e, dict):
                issues.append("provenance.heatmaps entry is not an object")
                continue
            for key, credit_key in (("snapshot", "heatmap_snapshot"), ("exceedance", "heatmap_exceedance")):
                p = e.get(key)
                if not isinstance(p, dict) or not p.get("activity_id") or not isinstance(p.get("fetched_at"), str) or not p.get("fetched_at"):
                    issues.append(f"provenance.heatmaps[{e.get('study_date')}].{key} missing activity_id/fetched_at")
                else:
                    if p.get("credits") != spec.CREDITS[credit_key]:
                        issues.append(f"provenance.heatmaps[{e.get('study_date')}].{key} credits mismatch")
                    total_credits += int(p.get("credits") or 0)
    env_prov = prov.get("env_params")
    if not isinstance(env_prov, list) or [e.get("site_id") if isinstance(e, dict) else None for e in env_prov] != [s["id"] for s in spec.SITES]:
        issues.append("provenance.env_params site order/count mismatch")
    else:
        for e in env_prov:
            if not e.get("activity_id") or not e.get("fetched_at"):
                issues.append(f"provenance.env_params entry {e.get('site_id')} incomplete")
            if e.get("credits") != spec.CREDITS["env_params"]:
                issues.append(f"provenance.env_params entry {e.get('site_id')} credits mismatch")
            total_credits += int(e.get("credits") or 0)
    sat_prov = prov.get("satellite")
    sat_ids: list[str] = []
    if not isinstance(sat_prov, list):
        issues.append("provenance.satellite must be a list")
        sat_prov = []
    else:
        known_sites = [s["id"] for s in spec.SITES]
        sat_ids = [e.get("site_id") for e in sat_prov if isinstance(e, dict)]
        if any(i not in known_sites for i in sat_ids) or len(set(sat_ids)) != len(sat_ids):
            issues.append("provenance.satellite has unknown or duplicate site_id")
        elif sat_ids != [i for i in known_sites if i in sat_ids]:
            issues.append("provenance.satellite site order mismatch")
        for e in sat_prov:
            if not isinstance(e, dict) or not e.get("activity_id") or not e.get("fetched_at"):
                issues.append(f"provenance.satellite entry {e.get('site_id') if isinstance(e, dict) else e} incomplete")
                continue
            if e.get("credits") != spec.CREDITS["satellite"]:
                issues.append(f"provenance.satellite entry {e.get('site_id')} credits mismatch")
            total_credits += int(e.get("credits") or 0)

    hi = bundle.get("heat_intelligence")
    hi_prov = prov.get("heat_intelligence")
    if hi is not None:
        if not isinstance(hi_prov, dict) or not hi_prov.get("activity_id") or not isinstance(hi_prov.get("fetched_at"), str):
            issues.append("provenance.heat_intelligence missing activity_id/fetched_at")
        else:
            if hi_prov.get("credits") != spec.CREDITS["heat_intelligence"]:
                issues.append("provenance.heat_intelligence credits mismatch")
            total_credits += int(hi_prov.get("credits") or 0)
    elif expect_report:
        issues.append("heat_intelligence block is null")
    elif hi_prov is not None:
        issues.append("provenance.heat_intelligence present without a heat_intelligence block")

    if meta.get("credits_spent") != total_credits:
        issues.append(f"meta.credits_spent ({meta.get('credits_spent')}) != sum of provenance credits ({total_credits})")
    if isinstance(meta.get("credits_spent"), int) and meta["credits_spent"] > spec.TOTAL_BUDGET_CREDITS:
        issues.append(f"meta.credits_spent ({meta.get('credits_spent')}) exceeds the approved new-spend cap {spec.TOTAL_BUDGET_CREDITS}")
    complete = (
        isinstance(hm_prov, list)
        and len(hm_prov) == len(spec.STUDY_DATES)
        and isinstance(env_prov, list)
        and len(env_prov) == len(spec.SITES)
        and isinstance(sat_prov, list)
        and len(sat_prov) == len(spec.SITES)
        and hi is not None
    )
    if complete and total_credits != spec.TOTAL_BUDGET_CREDITS:
        issues.append(f"complete bundle provenance credits ({total_credits}) != {spec.TOTAL_BUDGET_CREDITS}")

    # --- observations -----------------------------------------------------
    observations = bundle.get("observations")
    tiles_by_date: dict[str, dict] = {}
    if not isinstance(observations, list) or len(observations) != len(spec.STUDY_DATES):
        issues.append(f"observations must have {len(spec.STUDY_DATES)} entries")
    else:
        dates = [o.get("study_date") if isinstance(o, dict) else None for o in observations]
        if dates != list(spec.STUDY_DATES):
            issues.append(f"observations study_date order mismatch: {dates}")
        for o in observations:
            if not isinstance(o, dict):
                issues.append("observations entry is not an object")
                continue
            date = o.get("study_date")
            if o.get("label") != spec.STUDY_DATE_LABELS.get(date):
                issues.append(f"observation {date}: label mismatch")
            _validate_tile_layer(o.get("tiles"), o.get("zones"), str(date), issues)
            if isinstance(o.get("tiles"), list):
                tiles_by_date[date] = {t.get("id"): t for t in o["tiles"] if isinstance(t, dict)}
        primary_obs = next((o for o in observations if isinstance(o, dict) and o.get("study_date") == spec.STUDY_DATE), None)
        if primary_obs is None:
            issues.append("observations missing primary Study Date")
        else:
            if bundle.get("tiles") != primary_obs.get("tiles"):
                issues.append("top-level tiles do not mirror the primary (2025-09-20) observation")
            if bundle.get("zones") != primary_obs.get("zones"):
                issues.append("top-level zones do not mirror the primary (2025-09-20) observation")

    # --- sites --------------------------------------------------------------
    sites = bundle.get("sites") or []
    expected_ids = [s["id"] for s in spec.SITES]
    if [s.get("id") if isinstance(s, dict) else None for s in sites] != expected_ids:
        issues.append(f"sites order/ids mismatch: {[s.get('id') if isinstance(s, dict) else s for s in sites]}")
    primary_tiles = tiles_by_date.get(spec.STUDY_DATE, {})
    spec_sites = {s["id"]: s for s in spec.SITES}
    for s in sites:
        if not isinstance(s, dict):
            issues.append("site entry is not an object")
            continue
        sid = s.get("id")
        ss = spec_sites.get(sid)
        if ss is None:
            continue
        if s.get("name") != ss["name"] or s.get("role") != ss["role"] or s.get("role_label") != ss["role_label"]:
            issues.append(f"site {sid} name/role mismatch")
        if s.get("address") != ss["address"]:
            issues.append(f"site {sid} address mismatch")
        if s.get("coordinates") != ss["coordinates"]:
            issues.append(f"site {sid} coordinates mismatch")
        tl = primary_tiles.get(s.get("tile_id"))
        if s.get("tile_id") not in primary_tiles:
            issues.append(f"site {sid} tile_id not in primary tiles")
        elif tl is not None:
            for k in TILE_METRIC_KEYS:
                if s.get(k) != tl.get(k):
                    issues.append(f"site {sid} {k} does not match primary tile")
        bd = s.get("by_date")
        if not isinstance(bd, dict):
            issues.append(f"site {sid} by_date missing")
        else:
            if set(bd.keys()) != set(spec.STUDY_DATES):
                issues.append(f"site {sid} by_date must cover {spec.STUDY_DATES}")
            for date in spec.STUDY_DATES:
                e = bd.get(date)
                if not isinstance(e, dict):
                    issues.append(f"site {sid} by_date missing {date}")
                    continue
                if "tile_id" not in e:
                    issues.append(f"site {sid} by_date[{date}] missing tile_id")
                for k in TILE_METRIC_KEYS:
                    if k not in e:
                        issues.append(f"site {sid} by_date[{date}] missing {k!r}")
                t = tiles_by_date.get(date, {}).get(e.get("tile_id"))
                if t is None:
                    issues.append(f"site {sid} by_date[{date}] tile_id not in that observation's tiles")
                else:
                    for k in TILE_METRIC_KEYS:
                        if e.get(k) != t.get(k):
                            issues.append(f"site {sid} by_date[{date}] {k} does not match the tile")
            pbd = bd.get(spec.STUDY_DATE)
            if isinstance(pbd, dict):
                for k in ("tile_id",) + TILE_METRIC_KEYS:
                    if pbd.get(k) != s.get(k):
                        issues.append(f"site {sid} by_date[{spec.STUDY_DATE}] {k} differs from top-level site field")
        env = s.get("env")
        if not isinstance(env, dict):
            issues.append(f"site {sid} env is missing")
        else:
            for k in ENV_KEYS:
                if k not in env:
                    issues.append(f"site {sid} env missing {k!r}")
            for k in ENV_NUMERIC_KEYS:
                v = env.get(k)
                if v is None:
                    issues.append(f"site {sid} env.{k} is null")
                elif not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(float(v)):
                    issues.append(f"site {sid} env.{k} is not numeric")
            if not isinstance(env.get("timezone"), str) or not env.get("timezone", "").strip():
                issues.append(f"site {sid} env.timezone is null or empty")
            if env.get("anchor_temperature_c") != s.get("snapshot_temp_c"):
                issues.append(f"site {sid} env.anchor_temperature_c != snapshot_temp_c")
        lc = s.get("land_cover")
        if lc is not None:
            if not isinstance(lc, dict):
                issues.append(f"site {sid} land_cover must be an object or null")
            else:
                for k in ("image_url", "image_year", "image_date", "segments", "buckets"):
                    if k not in lc:
                        issues.append(f"site {sid} land_cover missing {k!r}")
                if not isinstance(lc.get("segments"), dict) or not lc.get("segments"):
                    issues.append(f"site {sid} land_cover.segments empty")
                bk = lc.get("buckets") or {}
                for k in ("impervious_pct", "vegetation_pct", "bare_pct", "water_pct", "other_pct"):
                    if not isinstance(bk.get(k), (int, float)) or isinstance(bk.get(k), bool):
                        issues.append(f"site {sid} buckets.{k} not numeric")
                if all(isinstance(bk.get(k), (int, float)) and not isinstance(bk.get(k), bool) for k in ("impervious_pct", "vegetation_pct", "bare_pct", "water_pct", "other_pct")):
                    if abs(sum(float(bk[k]) for k in ("impervious_pct", "vegetation_pct", "bare_pct", "water_pct", "other_pct")) - 100.0) > 0.11:
                        issues.append(f"site {sid} buckets do not sum to ~100")
                url = lc.get("image_url") or ""
                if not url.startswith(f"{spec.SATELLITE_PUBLIC_URL_PREFIX}/{sid}."):
                    issues.append(f"site {sid} image_url prefix/name wrong: {url!r}")
                else:
                    img = root / "web" / "public" / url.lstrip("/")
                    if not img.is_file() or img.stat().st_size == 0:
                        issues.append(f"site {sid} satellite image missing or empty: {img}")
                if sid not in sat_ids:
                    issues.append(f"site {sid} has land_cover but no completed satellite provenance")

    # --- reference points ---------------------------------------------------
    refs = bundle.get("reference_points")
    if refs != []:
        issues.append("reference_points must be [] in v2.0")

    # --- heat intelligence + PDF -------------------------------------------
    if hi is not None:
        if not isinstance(hi, dict):
            issues.append("heat_intelligence must be an object or null")
        else:
            for k in ("title", "anchor_tile_id", "anchor_coordinates", "anchor_snapshot_temp_f", "analyses", "pdf_url"):
                if k not in hi:
                    issues.append(f"heat_intelligence missing {k!r}")
            if hi.get("title") != spec.HEAT_INTELLIGENCE_TITLE:
                issues.append("heat_intelligence.title mismatch")
            tiles = bundle.get("tiles") or []
            tile_by_id = {t.get("id"): t for t in tiles if isinstance(t, dict)}
            at = tile_by_id.get(hi.get("anchor_tile_id"))
            if at is None:
                issues.append("heat_intelligence.anchor_tile_id not in primary tiles")
            else:
                try:
                    expected_anchor = pick_anchor_tile([t for t in tiles if isinstance(t, dict)])
                    if hi.get("anchor_tile_id") != expected_anchor.get("id"):
                        issues.append("heat_intelligence.anchor_tile_id is not the highest-score tile (tie-break lowest id)")
                except Exception:
                    issues.append("heat_intelligence anchor could not be verified")
                if hi.get("anchor_coordinates") != at.get("centroid"):
                    issues.append("heat_intelligence.anchor_coordinates do not match anchor tile centroid")
                try:
                    if hi.get("anchor_snapshot_temp_f") != anchor_temperature_f(float(at["snapshot_temp_c"])):
                        issues.append("heat_intelligence.anchor_snapshot_temp_f does not match anchor tile temperature")
                except Exception:
                    issues.append("heat_intelligence.anchor_snapshot_temp_f could not be verified")
            if hi.get("analyses") != list(spec.HEAT_INTELLIGENCE_ANALYSES):
                issues.append("heat_intelligence.analyses mismatch")
            if hi.get("pdf_url") != spec.REPORT_PUBLIC_URL:
                issues.append("heat_intelligence.pdf_url mismatch")
            pdf = root / "web" / "public" / spec.REPORT_PUBLIC_URL.lstrip("/")
            if not pdf.is_file() or pdf.stat().st_size == 0:
                issues.append(f"heat intelligence PDF missing or empty: {pdf}")
            else:
                with pdf.open("rb") as fh:
                    if fh.read(5) != b"%PDF-":
                        issues.append(f"heat intelligence PDF has bad magic: {pdf}")

    # --- methodology / limitations / legacy copy -----------------------------
    meth = bundle.get("methodology") or {}
    for k in ("score", "bands", "zones", "units", "data_caveats"):
        if k not in meth:
            issues.append(f"methodology missing {k!r}")
    if meth.get("bands") != spec.METHODOLOGY["bands"]:
        issues.append("methodology.bands mismatch")
    caveats = meth.get("data_caveats")
    if not isinstance(caveats, list) or len(caveats) < 4 or not all(isinstance(c, str) and c.strip() for c in caveats):
        issues.append("methodology.data_caveats missing or too short")
    limitations = meta.get("limitations")
    if not isinstance(limitations, list) or len(limitations) < 5 or not all(isinstance(c, str) and c.strip() for c in limitations):
        issues.append("meta.limitations missing or too short")

    try:
        import json

        full_text = json.dumps(bundle, ensure_ascii=False).lower()
        for token in LEGACY_TOKENS:
            if token in full_text:
                issues.append(f"legacy or removed text {token!r} still present in bundle")
    except Exception:
        pass
    return issues
