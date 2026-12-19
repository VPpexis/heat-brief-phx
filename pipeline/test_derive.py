"""Unit tests for the Heat Brief PHX v2.0 derivation rules, bundle and cache keying.

Run from the repo root:  python -m unittest discover -s pipeline -p "test_*.py"
"""

from __future__ import annotations

import base64
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import derive  # noqa: E402
import fortyguard  # noqa: E402
import spec  # noqa: E402

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64


# ---------------------------------------------------------------------------
# Synthetic AOI tile factories (all tiles inside the v2.0 Central Phoenix AOI)
# ---------------------------------------------------------------------------
def _ring(x0: float, y0: float, x1: float, y1: float) -> list:
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def _aoi_edges() -> tuple[float, float, float, float]:
    b = spec.AOI["bounds"]
    return b["west"], b["east"], b["south"], b["north"]


def make_features(values: list[float], prop: str) -> list[dict]:
    w, e, s, n = _aoi_edges()
    cols, rows = 4, 3
    assert len(values) == cols * rows
    feats = []
    k = 0
    for r in range(rows):
        for c in range(cols):
            x0 = w + (e - w) * c / cols
            x1 = w + (e - w) * (c + 1) / cols
            y0 = s + (n - s) * r / rows
            y1 = s + (n - s) * (r + 1) / rows
            feats.append(
                {
                    "id": str(k),
                    "type": "Feature",
                    "properties": {"tile_id": k, prop: values[k]},
                    "geometry": {"type": "Polygon", "coordinates": [_ring(x0, y0, x1, y1)]},
                }
            )
            k += 1
    return feats


def make_snapshot_result(temps: list[float]) -> dict:
    return {"map_data": {"type": "FeatureCollection", "features": make_features(temps, "temperature")}, "stats_data": {}}


def make_exceedance_result(excs: list[float]) -> dict:
    return {
        "map_data": {
            "type": "FeatureCollection",
            "features": make_features(excs, "value"),
            "metadata": {"units": "hour"},
        },
        "stats_data": {"units": "hour"},
    }


def make_layers() -> dict[str, dict]:
    base_t = [33.0, 33.5, 34.0, 34.5, 35.0, 35.5, 36.0, 36.5, 37.0, 37.5, 38.0, 38.5]
    base_e = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.5, 12.5]
    layers = {}
    for i, date in enumerate(spec.STUDY_DATES):
        temps = [round(t + 0.3 * i, 2) for t in base_t]
        excs = [round(x + 0.5 * i, 2) for x in base_e]
        layers[date] = derive.build_tile_layer(make_snapshot_result(temps), make_exceedance_result(excs))
    return layers


def make_env(anchor: float) -> dict:
    return {
        "anchor_temperature_c": anchor,
        "apparent_temperature_c": round(anchor + 1.5, 2),
        "wet_bulb_temperature_c": 22.5,
        "relative_humidity_percent": 25.0,
        "air_quality_idx": 55.0,
        "solar_irradiance_ghi_w_m2": 770.5,
        "elevation_m": 330.0,
        "timezone": "GMT-7",
    }


def make_land_cover(site_id: str) -> dict:
    return {
        "image_url": f"/data/satellite/{site_id}.png",
        "image_year": None,
        "image_date": None,
        "segments": {"building": 60.0, "tree": 20.0, "earth, ground": 20.0},
        "buckets": {"impervious_pct": 60.0, "vegetation_pct": 20.0, "bare_pct": 20.0, "water_pct": 0.0, "other_pct": 0.0},
    }


def make_provenance() -> dict:
    return {
        "heatmaps": [
            {
                "study_date": date,
                "snapshot": {"activity_id": f"snap-{date}", "credits": 4220, "fetched_at": "2026-12-19T00:00:00Z"},
                "exceedance": {"activity_id": f"exc-{date}", "credits": 4220, "fetched_at": "2026-12-19T00:00:00Z"},
            }
            for date in spec.STUDY_DATES
        ],
        "env_params": [
            {"site_id": s["id"], "activity_id": f"env-{s['id']}", "credits": 2900, "fetched_at": "2026-12-19T00:00:00Z"}
            for s in spec.SITES
        ],
        "satellite": [
            {"site_id": s["id"], "activity_id": f"sat-{s['id']}", "credits": 14400, "fetched_at": "2026-12-19T00:00:00Z"}
            for s in spec.SITES
        ],
        "heat_intelligence": {"activity_id": "hi-1", "credits": 8600, "fetched_at": "2026-12-19T00:00:00Z"},
    }


def make_bundle_and_root(root: Path) -> tuple[dict, dict]:
    layers = make_layers()
    observations = [{"study_date": d, "tile_layer": layers[d]} for d in spec.STUDY_DATES]
    site_locations_by_date = {
        d: {s["id"]: derive.locate_site_tile(s, layers[d]["tiles"]) for s in spec.SITES} for d in spec.STUDY_DATES
    }
    primary_tiles = {t["id"]: t for t in layers[spec.STUDY_DATE]["tiles"]}
    env_by_site = {}
    for s in spec.SITES:
        loc = site_locations_by_date[spec.STUDY_DATE][s["id"]]
        env_by_site[s["id"]] = make_env(primary_tiles[loc["tile_id"]]["snapshot_temp_c"])
    land_cover_by_site = {s["id"]: make_land_cover(s["id"]) for s in spec.SITES}
    anchor_tile = derive.pick_anchor_tile(layers[spec.STUDY_DATE]["tiles"])
    heat_intelligence = {
        "anchor": {
            "tile_id": anchor_tile["id"],
            "lat": round(anchor_tile["centroid"]["lat"], 6),
            "lon": round(anchor_tile["centroid"]["lon"], 6),
            "temp_f": derive.anchor_temperature_f(anchor_tile["snapshot_temp_c"]),
        },
        "summary": "Synthetic test summary.",
    }
    bundle = derive.build_bundle(
        generated_at="2026-12-19T00:00:00Z",
        observations=observations,
        site_locations_by_date=site_locations_by_date,
        env_by_site=env_by_site,
        land_cover_by_site=land_cover_by_site,
        heat_intelligence=heat_intelligence,
        provenance=make_provenance(),
        credits_spent=spec.TOTAL_BUDGET_CREDITS,
        extra_limitations=derive.dynamic_limitations(observations, site_locations_by_date),
    )
    sat_dir = root / "web" / "public" / "data" / "satellite"
    sat_dir.mkdir(parents=True, exist_ok=True)
    for s in spec.SITES:
        (sat_dir / f"{s['id']}.png").write_bytes(PNG_BYTES)
    pdf_dir = root / "web" / "public" / "downloads"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    (pdf_dir / "fortyguard-heat-intelligence-report.pdf").write_bytes(b"%PDF-1.7\n" + b"0" * 2000)
    return bundle, {"layers": layers, "sites": site_locations_by_date}


class SeverityTests(unittest.TestCase):
    def test_uniform_values_all_tie_at_fifty(self):
        pct = derive.average_rank_percentiles([38.81] * 131)
        self.assertEqual(len(pct), 131)
        for p in pct:
            self.assertAlmostEqual(p, 50.0)

    def test_average_rank_with_ties(self):
        pct = derive.average_rank_percentiles([1.0, 2.0, 2.0, 4.0])
        self.assertEqual([round(p, 6) for p in pct], [0.0, 50.0, 50.0, 100.0])

    def test_single_tile_is_fifty(self):
        self.assertEqual(derive.average_rank_percentiles([7.0]), [50.0])

    def test_score_is_mean_of_two_percentiles_rounded_1dp(self):
        temps = [30.0, 31.0, 32.0, 33.0]
        excs = [4.0, 4.0, 4.0, 10.0]
        pt = derive.average_rank_percentiles(temps)
        pe = derive.average_rank_percentiles(excs)
        scores = [round((a + b) / 2.0, 1) for a, b in zip(pt, pe)]
        self.assertEqual(scores, [16.7, 33.3, 50.0, 100.0])

    def test_band_boundaries(self):
        self.assertEqual(derive.severity_band(0.0), "Low")
        self.assertEqual(derive.severity_band(24.9), "Low")
        self.assertEqual(derive.severity_band(25.0), "Moderate")
        self.assertEqual(derive.severity_band(49.9), "Moderate")
        self.assertEqual(derive.severity_band(50.0), "High")
        self.assertEqual(derive.severity_band(74.9), "High")
        self.assertEqual(derive.severity_band(75.0), "Extreme")
        self.assertEqual(derive.severity_band(100.0), "Extreme")


class ZoneTests(unittest.TestCase):
    def test_four_distinct_quadrants_get_expected_labels(self):
        temps = [40.0] * 4 + [39.5] * 4 + [34.0] * 4 + [33.5] * 4
        excs = [12.0] * 4 + [5.0] * 4 + [11.0] * 4 + [4.0] * 4
        cluster_labels, assignment, _stats, diag = derive.assign_zones(temps, excs)
        self.assertEqual(diag["distinct_clusters"], 4)
        zone_by_label = {label: (zone_id, cluster) for cluster, (zone_id, label) in assignment.items()}
        self.assertEqual(zone_by_label["Hot & Persistent"][0], 0)
        self.assertEqual(zone_by_label["Hot & Brief"][0], 1)
        self.assertEqual(zone_by_label["Cooler & Persistent"][0], 2)
        self.assertEqual(zone_by_label["Cooler & Brief"][0], 3)
        self.assertEqual({cluster_labels[i] for i in range(0, 4)}, {zone_by_label["Hot & Persistent"][1]})
        self.assertEqual({cluster_labels[i] for i in range(4, 8)}, {zone_by_label["Hot & Brief"][1]})
        self.assertEqual({cluster_labels[i] for i in range(8, 12)}, {zone_by_label["Cooler & Persistent"][1]})
        self.assertEqual({cluster_labels[i] for i in range(12, 16)}, {zone_by_label["Cooler & Brief"][1]})
        again = derive.assign_zones(temps, excs)
        self.assertEqual(cluster_labels, again[0])
        self.assertEqual(assignment, again[1])

    def test_identical_points_collapse_deterministically_to_zone_zero(self):
        temps = [38.81] * 131
        excs = [11.0] * 131
        cluster_labels, assignment, _stats, diag = derive.assign_zones(temps, excs)
        self.assertEqual(set(cluster_labels), {0})
        self.assertEqual(diag["distinct_clusters"], 1)
        self.assertEqual(assignment[0], (0, "Hot & Persistent"))
        self.assertEqual(assignment[1], (1, "Hot & Brief"))
        self.assertEqual(assignment[2], (2, "Cooler & Persistent"))
        self.assertEqual(assignment[3], (3, "Cooler & Brief"))


class GeometryTests(unittest.TestCase):
    def test_point_in_polygon_and_centroid(self):
        ring = [[-112.09, 33.43], [-112.08, 33.43], [-112.08, 33.44], [-112.09, 33.44], [-112.09, 33.43]]
        geom = {"type": "Polygon", "coordinates": [ring]}
        self.assertTrue(derive.point_in_geometry(-112.085, 33.435, geom))
        self.assertFalse(derive.point_in_geometry(-112.095, 33.435, geom))
        self.assertTrue(derive.point_in_geometry(-112.09, 33.435, geom))
        c = derive.geometry_centroid(geom)
        self.assertAlmostEqual(c["lon"], -112.085, places=6)
        self.assertAlmostEqual(c["lat"], 33.435, places=6)

    def test_locate_site_prefers_containing_tile_then_nearest_centroid(self):
        tiles = [
            {
                "id": "0",
                "geometry": {"type": "Polygon", "coordinates": [[[-112.09, 33.43], [-112.08, 33.43], [-112.08, 33.44], [-112.09, 33.44], [-112.09, 33.43]]]},
                "centroid": {"lat": 33.435, "lon": -112.085},
            },
            {
                "id": "1",
                "geometry": {"type": "Polygon", "coordinates": [[[-112.08, 33.43], [-112.07, 33.43], [-112.07, 33.44], [-112.08, 33.44], [-112.08, 33.43]]]},
                "centroid": {"lat": 33.435, "lon": -112.075},
            },
        ]
        inside = derive.locate_site_tile({"coordinates": {"lat": 33.435, "lon": -112.074}}, tiles)
        self.assertEqual(inside["tile_id"], "1")
        self.assertEqual(inside["method"], "point_in_polygon")
        outside = derive.locate_site_tile({"coordinates": {"lat": 33.435, "lon": -112.095}}, tiles)
        self.assertEqual(outside["tile_id"], "0")
        self.assertEqual(outside["method"], "nearest_centroid")
        self.assertGreater(outside["distance_m"], 500)

    def test_tile_sort_key_numeric(self):
        self.assertEqual(sorted(["10", "2", "0", "130"], key=derive.tile_sort_key), ["0", "2", "10", "130"])


class BucketTests(unittest.TestCase):
    def test_bucket_mapping_and_sum(self):
        segments = {
            "building": 41.68,
            "sky": 0.68,
            "tree": 28.99,
            "road, route": 0.88,
            "grass": 18.39,
            "earth, ground": 8.68,
            "others": 0.71,
        }
        buckets = derive.compute_buckets(segments)
        self.assertAlmostEqual(sum(buckets.values()), 100.0, places=6)
        self.assertEqual(list(buckets.keys()), ["impervious_pct", "vegetation_pct", "bare_pct", "water_pct", "other_pct"])
        self.assertEqual(buckets["vegetation_pct"], 47.4)
        self.assertEqual(buckets["impervious_pct"], 42.5)
        self.assertEqual(buckets["bare_pct"], 8.7)
        self.assertEqual(buckets["water_pct"], 0.0)
        self.assertEqual(buckets["other_pct"], 1.4)

    def test_mixed_buckets(self):
        segments = {"building": 62.61, "tree": 2.25, "road, route": 10.15, "earth, ground": 13.23, "plant": 2.93, "others": 8.83}
        buckets = derive.compute_buckets(segments)
        self.assertEqual(buckets, {"impervious_pct": 72.8, "vegetation_pct": 5.2, "bare_pct": 13.2, "water_pct": 0.0, "other_pct": 8.8})
        self.assertAlmostEqual(sum(buckets.values()), 100.0, places=6)

    def test_water_and_unknown_labels(self):
        buckets = derive.compute_buckets({"sea": 10.0, "roof?": 90.0})
        self.assertEqual(buckets["water_pct"], 10.0)
        self.assertEqual(buckets["other_pct"], 90.0)


class EnvParamsTests(unittest.TestCase):
    def _result(self, timestamps, apparent, humidity):
        return {
            "metadata": {"timezone": "America/Phoenix", "timezone_offset_hours": -7, "timestamps": timestamps},
            "locations": [
                {
                    "lat": 33.43285,
                    "lon": -112.00679,
                    "elevation": 335.0,
                    "parameters": {
                        "apparent_temperature_celsius": apparent,
                        "wet_bulb_temperature_celsius": [20.0, 21.0, 22.0][: len(apparent)],
                        "relative_humidity_percent": humidity,
                        "air_quality:idx": [50.0, 55.5, 60.0][: len(apparent)],
                    },
                    "solar_irradiance": {"clear_sky": {"ghi": 771.89}},
                }
            ],
        }

    def test_picks_14_local_index_from_parallel_arrays(self):
        ts = ["2025-09-20T12:00:00-07:00", "2025-09-20T14:00:00-07:00", "2025-09-20T16:00:00-07:00"]
        res = self._result(ts, [30.0, 40.1, 41.0], [20.0, 25.3, 22.0])
        env, diag = derive.parse_env_params(res, "site", 38.81)
        self.assertEqual(diag["picked_index"], 1)
        self.assertEqual(env["apparent_temperature_c"], 40.1)
        self.assertEqual(env["wet_bulb_temperature_c"], 21.0)
        self.assertEqual(env["relative_humidity_percent"], 25.3)
        self.assertEqual(env["air_quality_idx"], 55.5)
        self.assertEqual(env["solar_irradiance_ghi_w_m2"], 771.89)
        self.assertEqual(env["elevation_m"], 335.0)
        self.assertEqual(env["anchor_temperature_c"], 38.81)
        self.assertEqual(env["timezone"], "GMT-7")

    def test_utc_timestamps_converted_to_metadata_offset(self):
        ts = ["2025-09-20T19:00:00Z", "2025-09-20T21:00:00Z"]
        res = self._result(ts, [30.0, 40.0], [20.0, 26.0])
        env, diag = derive.parse_env_params(res, "site", 38.81)
        self.assertEqual(diag["picked_index"], 1)
        self.assertEqual(env["apparent_temperature_c"], 40.0)

    def test_nulls_are_preserved(self):
        res = self._result(["2025-09-20T14:00:00-07:00"], [None], [None])
        env, _ = derive.parse_env_params(res, "site", 38.81)
        self.assertIsNone(env["apparent_temperature_c"])
        self.assertIsNone(env["relative_humidity_percent"])
        self.assertEqual(env["solar_irradiance_ghi_w_m2"], 771.89)


class SatelliteTests(unittest.TestCase):
    def _result(self, image_field="original_image", payload=None, segments=None, legend=None):
        res = {
            "image_year": None,
            "image_date": None,
            "segmentation": {"segments": segments, "image_legend": legend, "image_content": "AAAA"},
        }
        res[image_field] = payload
        return res

    def test_png_list_payload_and_legacy_field(self):
        b64 = base64.b64encode(PNG_BYTES).decode()
        segs = {"building": 60.0, "tree": 10.0, "road, route": 10.0, "earth, ground": 10.0, "sea": 5.0, "others": 5.0}
        parsed = derive.parse_satellite(self._result(payload=[b64], segments=segs), "site")
        self.assertEqual(parsed["ext"], "png")
        self.assertEqual(parsed["image_bytes"], PNG_BYTES)
        lc = parsed["land_cover"]
        self.assertEqual(lc["image_url"], "/data/satellite/site.png")
        self.assertIsNone(lc["image_year"])
        self.assertIsNone(lc["image_date"])
        self.assertEqual(lc["buckets"], {"impervious_pct": 70.0, "vegetation_pct": 10.0, "bare_pct": 10.0, "water_pct": 5.0, "other_pct": 5.0})
        legacy = derive.parse_satellite(self._result(image_field="orignal_image", payload=b64, segments=segs), "site")
        self.assertEqual(legacy["ext"], "png")

    def test_jpeg_string_payload_detected(self):
        b64 = base64.b64encode(JPG_BYTES).decode()
        segs = {"building": 100.0}
        parsed = derive.parse_satellite(self._result(payload=b64, segments=segs), "site")
        self.assertEqual(parsed["ext"], "jpg")
        self.assertEqual(parsed["land_cover"]["image_url"], "/data/satellite/site.jpg")

    def test_numeric_segment_ids_resolved_through_legend(self):
        b64 = base64.b64encode(PNG_BYTES).decode()
        segs = {"0": 0.5, "1": 0.3, "2": 0.2}
        legend = {"0": "building", "1": "tree", "2": "earth, ground"}
        parsed = derive.parse_satellite(self._result(payload=b64, segments=segs, legend=legend), "site")
        lc = parsed["land_cover"]
        self.assertEqual(lc["segments"], {"building": 50.0, "tree": 30.0, "earth, ground": 20.0})
        self.assertEqual(lc["buckets"]["impervious_pct"], 50.0)
        self.assertEqual(lc["buckets"]["vegetation_pct"], 30.0)
        self.assertEqual(lc["buckets"]["bare_pct"], 20.0)


class HeatmapParsingTests(unittest.TestCase):
    def test_temperature_property_preferred_over_average_temperature(self):
        feats = make_features([35.0] * 12, "temperature")
        for f in feats:
            f["properties"]["average_temperature"] = 99.0
        rows, diag = derive.parse_snapshot_heatmap({"map_data": {"features": feats}})
        self.assertEqual(diag["temperature_property"], {"temperature": 12})
        self.assertTrue(all(r["temp_raw"] == 35.0 for r in rows))

    def test_heatmap_join_and_layer_on_uniform_tiles(self):
        def feat(i):
            ring = [[-112.0885 + i * 0.001, 33.4335], [-112.0875 + i * 0.001, 33.4335], [-112.0875 + i * 0.001, 33.4344], [-112.0885 + i * 0.001, 33.4344], [-112.0885 + i * 0.001, 33.4335]]
            return {"id": str(i), "type": "Feature", "properties": {"tile_id": i}, "geometry": {"type": "Polygon", "coordinates": [ring]}}

        snap = {"map_data": {"type": "FeatureCollection", "features": []}}
        exc = {"map_data": {"type": "FeatureCollection", "features": [], "metadata": {"units": "hour"}}}
        for i in range(6):
            f = feat(i)
            f["properties"]["average_temperature"] = 38.81
            snap["map_data"]["features"].append(f)
            g = feat(i)
            g["properties"]["value"] = 11
            exc["map_data"]["features"].append(g)
        layer = derive.build_tile_layer(snap, exc)
        self.assertEqual(len(layer["tiles"]), 6)
        self.assertTrue(all(t["severity_score"] == 50.0 and t["severity_band"] == "High" for t in layer["tiles"]))
        self.assertEqual(sum(z["tile_count"] for z in layer["zones"]), 6)
        self.assertIsNone(layer["zones"][3]["mean_severity_score"])
        self.assertTrue(layer["diagnostics"]["collapsed"])
        self.assertEqual(derive.pick_anchor_tile(layer["tiles"])["id"], "0")

    def test_wrong_exceedance_units_rejected(self):
        snap = {"map_data": {"features": [{"id": "0", "properties": {"temperature": 38.0}, "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}}]}}
        exc = {
            "map_data": {
                "features": [{"id": "0", "properties": {"value": 99}, "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}}],
                "metadata": {"units": "percent"},
            }
        }
        with self.assertRaises(derive.DataAnomaly):
            derive.build_tile_layer(snap, exc)


class SpecTests(unittest.TestCase):
    def test_budget_ledger_is_exact(self):
        self.assertEqual(spec.STUDY_DATES, ["2023-09-20", "2024-09-20", "2025-09-20"])
        self.assertEqual(spec.STUDY_DATE, "2025-09-20")
        self.assertEqual(spec.TOTAL_BUDGET_CREDITS, 85820)
        self.assertEqual(spec.PRIOR_CREDITS_SPENT, 54540)
        self.assertEqual(spec.TOTAL_CREDITS_SPENT, 140360)
        self.assertEqual(
            spec.CREDITS,
            {"heatmap_snapshot": 4220, "heatmap_exceedance": 4220, "env_params": 2900, "satellite": 14400, "heat_intelligence": 8600},
        )

    def test_sites_are_airport_capitol_amusement_park(self):
        self.assertEqual(
            [(s["id"], s["role"], s["role_label"], s["coordinates"]) for s in spec.SITES],
            [
                ("phoenix-sky-harbor-airport", "airport", "Airport", {"lat": 33.43285, "lon": -112.00679}),
                ("arizona-state-capitol", "capitol", "Capitol", {"lat": 33.44812, "lon": -112.09721}),
                ("enchanted-island", "amusement_park", "Amusement park", {"lat": 33.47499, "lon": -112.08788}),
            ],
        )
        self.assertEqual(spec.REFERENCE_POINTS, [])
        self.assertEqual(spec.CITATIONS, [])

    def test_aoi_bounds_center_and_polygon(self):
        aoi = spec.AOI
        self.assertEqual(aoi["id"], "central-phoenix-airport-capitol-encanto")
        self.assertEqual(aoi["name"], "Central Phoenix")
        self.assertEqual(aoi["place"], "Arizona")
        self.assertEqual(aoi["bounds"], {"west": -112.1032, "east": -112.0008, "south": 33.42885, "north": 33.47899})
        self.assertEqual(aoi["center"], {"lat": 33.45392, "lon": -112.052})
        self.assertEqual(aoi["approximate_area_km2"], 52.9)
        self.assertEqual(
            aoi["polygon"]["coordinates"][0],
            [
                [-112.1032, 33.42885],
                [-112.0008, 33.42885],
                [-112.0008, 33.47899],
                [-112.1032, 33.47899],
                [-112.1032, 33.42885],
            ],
        )

    def test_heatmap_request_bodies_per_study_date(self):
        for date in spec.STUDY_DATES:
            snap = spec.heatmap_snapshot_body(date)
            self.assertEqual(snap["analytic_type"], "tcm")
            self.assertEqual(snap["granularity"], 100)
            self.assertEqual(snap["date_time"], {"start_date": date, "filter_type": 1, "start_time": "14:00"})
            fc = snap["polygon_aoi"]
            self.assertEqual(fc["type"], "FeatureCollection")
            self.assertEqual(fc["features"][0]["geometry"]["type"], "Polygon")
            ring = fc["features"][0]["geometry"]["coordinates"][0]
            self.assertEqual(ring[0], [-112.1032, 33.42885])
            self.assertEqual(ring[1], [-112.0008, 33.42885])
            self.assertEqual(ring[2], [-112.0008, 33.47899])
            self.assertEqual(ring[3], [-112.1032, 33.47899])
            self.assertEqual(ring[4], ring[0])
            exc = spec.heatmap_exceedance_body(date)
            self.assertEqual(exc["analytic_type"], "exceedance")
            self.assertEqual(exc["threshold"], 35)
            self.assertEqual(exc["direction"], "above")
            self.assertEqual(exc["granularity"], 100)
            self.assertEqual(exc["date_time"], {"start_date": date, "filter_type": 3})
            self.assertEqual(exc["polygon_aoi"], snap["polygon_aoi"])
        # Different dates produce different canonical request keys.
        keys = {fortyguard.request_key("/v1/heatmap", spec.heatmap_snapshot_body(d)) for d in spec.STUDY_DATES}
        self.assertEqual(len(keys), 3)

    def test_primary_date_request_bodies(self):
        env = spec.env_params_body(33.43285, -112.00679, 41.2)
        self.assertEqual(env["date_time"], {"start_date": "2025-09-20", "filter_type": 1, "start_time": "14:00"})
        self.assertEqual(env["temperature"], 41.2)
        self.assertNotIn("analysis", env)
        sat = spec.satellite_body(33.43285, -112.00679)
        self.assertEqual(sat["sat"], {"latitude": 33.43285, "longitude": -112.00679})
        self.assertEqual(sat["date_time"], {"start_date": "2025-09-20", "filter_type": 3})
        self.assertEqual(sat["granularity"], 100)
        hi = spec.heat_intelligence_body(33.44, -112.08, 101.8)
        self.assertEqual(hi["date"], "2025-09-20")
        self.assertEqual(hi["temperature"], 101.8)
        self.assertEqual(hi["analysis"], ["environmental", "urban"])

    def test_heat_intelligence_anchor_temperature_conversion(self):
        self.assertEqual(derive.anchor_temperature_f(38.81), 101.9)
        self.assertEqual(derive.anchor_temperature_f(37.77), 100.0)
        self.assertEqual(derive.anchor_temperature_f(41.2), 106.2)


class BundleV2Tests(unittest.TestCase):
    def test_complete_bundle_passes_validation_and_mirrors_primary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle, ctx = make_bundle_and_root(root)
            issues = derive.validate_bundle(bundle, root, expect_report=True)
            self.assertEqual(issues, [])

            self.assertNotIn("context", bundle)
            self.assertEqual([o["study_date"] for o in bundle["observations"]], spec.STUDY_DATES)
            self.assertEqual([o["label"] for o in bundle["observations"]], ["2023", "2024", "2025"])
            self.assertEqual(bundle["tiles"], bundle["observations"][2]["tiles"])
            self.assertEqual(bundle["zones"], bundle["observations"][2]["zones"])
            self.assertEqual(bundle["meta"]["schema_version"], "2.0")
            self.assertEqual(bundle["meta"]["methodology_version"], "2.0")
            self.assertEqual(bundle["meta"]["available_dates"], spec.STUDY_DATES)
            self.assertEqual(bundle["meta"]["study_date"], "2025-09-20")
            self.assertEqual(bundle["meta"]["credits_spent"], 85820)
            self.assertEqual(bundle["meta"]["prior_credits_spent"], 54540)
            self.assertEqual(bundle["meta"]["total_credits_spent"], 140360)
            self.assertEqual(bundle["meta"]["citations"], [])
            self.assertEqual(bundle["reference_points"], [])
            self.assertEqual(len(bundle["meta"]["provenance"]["heatmaps"]), 3)
            self.assertEqual([e["site_id"] for e in bundle["meta"]["provenance"]["env_params"]], [s["id"] for s in spec.SITES])
            self.assertEqual([e["site_id"] for e in bundle["meta"]["provenance"]["satellite"]], [s["id"] for s in spec.SITES])

            # Sites: order, roles, by_date, primary top-level fields
            self.assertEqual([s["id"] for s in bundle["sites"]], [s["id"] for s in spec.SITES])
            self.assertEqual([s["role"] for s in bundle["sites"]], ["airport", "capitol", "amusement_park"])
            layers = ctx["layers"]
            for s in bundle["sites"]:
                self.assertEqual(set(s["by_date"].keys()), set(spec.STUDY_DATES))
                for date in spec.STUDY_DATES:
                    tiles = {t["id"]: t for t in layers[date]["tiles"]}
                    loc = ctx["sites"][date][s["id"]]
                    self.assertEqual(loc["method"], "point_in_polygon")
                    t = tiles[loc["tile_id"]]
                    for k in ("tile_id", "snapshot_temp_c", "exceedance_hours", "severity_score", "severity_band", "zone_id", "zone_label"):
                        expected = t["id"] if k == "tile_id" else t[k]
                        self.assertEqual(s["by_date"][date][k], expected)
                for k in ("snapshot_temp_c", "exceedance_hours", "severity_score", "severity_band", "zone_id", "zone_label"):
                    self.assertEqual(s[k], s["by_date"]["2025-09-20"][k])
                self.assertEqual(s["env"]["anchor_temperature_c"], s["snapshot_temp_c"])
                self.assertIsNotNone(s["land_cover"])
            # Heat intelligence anchor is the highest-score primary tile
            primary_tiles = layers["2025-09-20"]["tiles"]
            anchor = derive.pick_anchor_tile(primary_tiles)
            self.assertEqual(bundle["heat_intelligence"]["anchor_tile_id"], anchor["id"])
            self.assertEqual(bundle["heat_intelligence"]["anchor_snapshot_temp_f"], derive.anchor_temperature_f(anchor["snapshot_temp_c"]))

    def test_validation_catches_legacy_copy_context_and_mirror_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle, _ctx = make_bundle_and_root(root)

            bad = copy.deepcopy(bundle)
            bad["context"] = {"why_this_aoi": []}
            issues = derive.validate_bundle(bad, root, expect_report=True)
            self.assertTrue(any("context" in i for i in issues), issues)

            bad = copy.deepcopy(bundle)
            bad["meta"]["limitations"].append("Legacy Central City South copy mentions Bethune.")
            issues = derive.validate_bundle(bad, root, expect_report=True)
            self.assertTrue(any("legacy" in i for i in issues), issues)

            bad = copy.deepcopy(bundle)
            bad["tiles"][0]["severity_score"] = 12.3
            issues = derive.validate_bundle(bad, root, expect_report=True)
            self.assertTrue(any("mirror" in i for i in issues), issues)

            bad = copy.deepcopy(bundle)
            bad["sites"][0]["env"]["apparent_temperature_c"] = None
            issues = derive.validate_bundle(bad, root, expect_report=True)
            self.assertTrue(any("apparent_temperature_c" in i for i in issues), issues)

            bad = copy.deepcopy(bundle)
            bad["meta"]["credits_spent"] = spec.PRIOR_CREDITS_SPENT
            bad["meta"]["total_credits_spent"] = spec.PRIOR_CREDITS_SPENT * 2
            issues = derive.validate_bundle(bad, root, expect_report=True)
            self.assertTrue(any("credits_spent" in i for i in issues), issues)

    def test_missing_satellite_is_allowed_with_null_land_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle, ctx = make_bundle_and_root(root)
            # Drop the last site's satellite completion + land_cover (failed call, free).
            failed_sid = spec.SITES[-1]["id"]
            bundle["sites"][-1]["land_cover"] = None
            prov = bundle["meta"]["provenance"]
            prov["satellite"] = [e for e in prov["satellite"] if e["site_id"] != failed_sid]
            bundle["meta"]["credits_spent"] = 85820 - 14400
            bundle["meta"]["total_credits_spent"] = 54540 + bundle["meta"]["credits_spent"]
            (root / "web" / "public" / "data" / "satellite" / f"{failed_sid}.png").unlink()
            issues = derive.validate_bundle(bundle, root, expect_report=True)
            self.assertEqual(issues, [])
            # Rebuilding via build_bundle adds the failure caveat dynamically.
            layers = ctx["layers"]
            obs = [{"study_date": d, "tile_layer": layers[d]} for d in spec.STUDY_DATES]
            lims = derive.dynamic_limitations(obs, ctx["sites"], satellite_failures={failed_sid: "API request failed"})
            self.assertTrue(any("Enchanted Island Amusement Park" in x and "land_cover is null" in x for x in lims), lims)

    def test_dynamic_limitations_cover_collapse_and_coverage(self):
        uniform = derive.build_tile_layer(make_snapshot_result([38.81] * 12), make_exceedance_result([11.0] * 12))
        self.assertTrue(uniform["diagnostics"]["collapsed"])
        obs = [{"study_date": "2025-09-20", "tile_layer": uniform}]
        sites = {
            "2025-09-20": {
                "phoenix-sky-harbor-airport": {"tile_id": "0", "method": "point_in_polygon", "distance_m": 0.0},
                "arizona-state-capitol": {"tile_id": "1", "method": "nearest_centroid", "distance_m": 250.0},
                "enchanted-island": {"tile_id": "2", "method": "point_in_polygon", "distance_m": 0.0},
            }
        }
        lims = derive.dynamic_limitations(obs, sites)
        self.assertTrue(any("2025-09-20" in x and "single catalog-cell value" in x for x in lims), lims)
        self.assertTrue(any("Arizona State Capitol" in x and "nearest tile centroid" in x for x in lims), lims)

    def test_dynamic_limitations_flag_unknown_land_cover_labels(self):
        lc = {
            "phoenix-sky-harbor-airport": {
                "segments": {"runway": 21.69, "others": 78.31},
                "buckets": {"impervious_pct": 0.0, "vegetation_pct": 0.0, "bare_pct": 0.0, "water_pct": 0.0, "other_pct": 100.0},
            },
            "arizona-state-capitol": {"segments": {"building": 100.0}, "buckets": {"other_pct": 0.0}},
            "enchanted-island": None,
        }
        lims = derive.dynamic_limitations([], {}, land_cover_by_site=lc)
        self.assertEqual(len(lims), 1)
        self.assertIn("Phoenix Sky Harbor International Airport", lims[0])
        self.assertIn("runway", lims[0])
        self.assertIn("21.69%", lims[0])
        self.assertIn("other_pct", lims[0])

    def test_build_bundle_requires_all_three_dates_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle, ctx = make_bundle_and_root(root)
            layers = ctx["layers"]
            obs = [{"study_date": d, "tile_layer": layers[d]} for d in spec.STUDY_DATES[:2]]
            with self.assertRaises(derive.DataAnomaly):
                derive.build_bundle(
                    generated_at="2026-12-19T00:00:00Z",
                    observations=obs,
                    site_locations_by_date=ctx["sites"],
                    env_by_site={s["id"]: bundle["sites"][0]["env"] for s in spec.SITES},
                    land_cover_by_site={s["id"]: None for s in spec.SITES},
                    heat_intelligence=None,
                    provenance={},
                    credits_spent=0,
                )


class CacheKeyTests(unittest.TestCase):
    def test_request_key_is_order_independent_and_endpoint_sensitive(self):
        body_a = {"b": 1, "a": {"y": 2, "x": [1, 2]}}
        body_b = {"a": {"x": [1, 2], "y": 2}, "b": 1}
        self.assertEqual(fortyguard.request_key("/v1/heatmap", body_a), fortyguard.request_key("/v1/heatmap", body_b))
        self.assertNotEqual(fortyguard.request_key("/v1/heatmap", body_a), fortyguard.request_key("/v1/satellite", body_a))
        self.assertEqual(len(fortyguard.request_key("/v1/heatmap", body_a)), 64)

    def test_redaction_replaces_signed_links(self):
        payload = {"data": {"result": {"download_link": "https://cdn.example/x.pdf?X-Amz-Signature=abc", "other": 1}}}
        red = fortyguard.redact_signed_urls(payload)
        self.assertEqual(red["data"]["result"]["download_link"], fortyguard.REDACTED)
        self.assertEqual(red["data"]["result"]["other"], 1)
        self.assertEqual(payload["data"]["result"]["download_link"], "https://cdn.example/x.pdf?X-Amz-Signature=abc")

    def test_status_payload_variants(self):
        completed = {"status": "success", "data": {"status": "Completed", "result": {"map_data": {"features": [1]}}}}
        status, result, has = fortyguard.parse_status_payload(completed)
        self.assertEqual(fortyguard.classify_status(status), "completed")
        self.assertTrue(has)
        self.assertEqual(result, {"map_data": {"features": [1]}})
        failed = {"data": {"status": "FAILED", "result": None}}
        status, _result, has = fortyguard.parse_status_payload(failed)
        self.assertEqual(fortyguard.classify_status(status), "failed")
        self.assertFalse(has)
        handoff = {"status": "success", "data": {"status": "Completed", "download_link": "https://x"}}
        status, result, has = fortyguard.parse_status_payload(handoff)
        self.assertEqual(fortyguard.classify_status(status), "completed")
        self.assertTrue(has)
        self.assertEqual(result, {"status": "Completed", "download_link": "https://x"})
        proc = {"status": "success", "data": {"activity_id": "a1", "status": "Processing", "result": None}}
        status, _result, has = fortyguard.parse_status_payload(proc)
        self.assertEqual(fortyguard.classify_status(status), "pending")
        self.assertFalse(has)

    def test_post_payload_activity_id_and_immediate_result(self):
        aid, res = fortyguard.parse_post_payload({"status": "success", "data": {"activity_id": "abc-123"}})
        self.assertEqual(aid, "abc-123")
        self.assertIsNone(res)
        aid, res = fortyguard.parse_post_payload({"data": {"status": "Completed", "result": {"ok": True}}})
        self.assertIsNone(aid)
        self.assertEqual(res, {"ok": True})

    def test_pipeline_reuses_cache_without_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            pipe = fortyguard.Pipeline(Path(tmp), client=None, offline=True)
            body = {"z": 1, "a": 2}
            key = fortyguard.request_key("/v1/heatmap", body)
            self.assertEqual(pipe.load_completed("p", key), None)
            with self.assertRaises(fortyguard.CacheMissError):
                pipe.fetch("p", "/v1/heatmap", body, credits=10)
            fortyguard.write_json_atomic(
                pipe.record_path("p", key),
                {"request_key": key, "product": "p", "endpoint": "/v1/heatmap", "request_body": body, "activity_id": "a1", "status": "Completed", "fetched_at": "t", "credits": 10, "response": {"data": {"status": "Completed", "result": {}}}},
            )
            out = pipe.fetch("p", "/v1/heatmap", body, credits=10)
            self.assertTrue(out.from_cache)
            self.assertFalse(out.posted)
            self.assertEqual(pipe.api_posts, 0)

    def test_pipeline_refuses_submission_beyond_new_credit_cap(self):
        class _NoSubmitClient:
            def submit(self, endpoint, body):  # pragma: no cover - must not be called
                raise AssertionError("submit must not be called when the credit cap would be exceeded")

        with tempfile.TemporaryDirectory() as tmp:
            pipe = fortyguard.Pipeline(Path(tmp), client=_NoSubmitClient(), max_new_credits=100)
            with self.assertRaises(fortyguard.FortyGuardError):
                pipe.fetch("p", "/v1/heatmap", {"a": 1}, credits=101)
            self.assertEqual(pipe.api_posts, 0)
            self.assertEqual(pipe.committed_credits, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
