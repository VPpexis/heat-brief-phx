"""Unit tests for the Heat Brief PHX derivation rules and cache keying.

Run from the repo root:  python -m unittest discover -s pipeline -p "test_*.py"
"""

from __future__ import annotations

import base64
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


class SeverityTests(unittest.TestCase):
    def test_uniform_values_all_tie_at_fifty(self):
        pct = derive.average_rank_percentiles([38.81] * 131)
        self.assertEqual(len(pct), 131)
        for p in pct:
            self.assertAlmostEqual(p, 50.0)

    def test_average_rank_with_ties(self):
        # values: 1, 2, 2, 4  -> avg ranks 1, 2.5, 2.5, 4 -> pct 0, 50, 50, 100
        pct = derive.average_rank_percentiles([1.0, 2.0, 2.0, 4.0])
        self.assertEqual([round(p, 6) for p in pct], [0.0, 50.0, 50.0, 100.0])

    def test_single_tile_is_fifty(self):
        self.assertEqual(derive.average_rank_percentiles([7.0]), [50.0])

    def test_score_is_mean_of_two_percentiles_rounded_1dp(self):
        temps = [30.0, 31.0, 32.0, 33.0]
        excs = [4.0, 4.0, 4.0, 10.0]
        pt = derive.average_rank_percentiles(temps)  # 0, 33.33, 66.67, 100
        pe = derive.average_rank_percentiles(excs)  # avg rank 2 for the three 4s -> 33.33, 33.33, 33.33, 100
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
        # 4 well-separated groups; group A hot+persistent, B hot+brief, C cool+persistent, D cool+brief
        temps = [40.0] * 4 + [39.5] * 4 + [34.0] * 4 + [33.5] * 4
        excs = [12.0] * 4 + [5.0] * 4 + [11.0] * 4 + [4.0] * 4
        cluster_labels, assignment, _stats, diag = derive.assign_zones(temps, excs)
        self.assertEqual(diag["distinct_clusters"], 4)
        zone_by_label = {label: (zone_id, cluster) for cluster, (zone_id, label) in assignment.items()}
        self.assertEqual(zone_by_label["Hot & Persistent"][0], 0)
        self.assertEqual(zone_by_label["Hot & Brief"][0], 1)
        self.assertEqual(zone_by_label["Cooler & Persistent"][0], 2)
        self.assertEqual(zone_by_label["Cooler & Brief"][0], 3)
        # membership matches the synthetic groups
        self.assertEqual({cluster_labels[i] for i in range(0, 4)}, {zone_by_label["Hot & Persistent"][1]})
        self.assertEqual({cluster_labels[i] for i in range(4, 8)}, {zone_by_label["Hot & Brief"][1]})
        self.assertEqual({cluster_labels[i] for i in range(8, 12)}, {zone_by_label["Cooler & Persistent"][1]})
        self.assertEqual({cluster_labels[i] for i in range(12, 16)}, {zone_by_label["Cooler & Brief"][1]})
        # deterministic across repeated runs
        again = derive.assign_zones(temps, excs)
        self.assertEqual(cluster_labels, again[0])
        self.assertEqual(assignment, again[1])

    def test_identical_points_collapse_deterministically_to_zone_zero(self):
        temps = [38.81] * 131
        excs = [11.0] * 131
        cluster_labels, assignment, _stats, diag = derive.assign_zones(temps, excs)
        self.assertEqual(set(cluster_labels), {0})
        self.assertEqual(diag["distinct_clusters"], 1)
        # tie-breaks by kmeans cluster index: cluster 0 -> Hot & Persistent, 1 -> Hot & Brief, 2 -> Cooler & Persistent, 3 -> Cooler & Brief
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
        # boundary counts as inside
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
        # vegetation = tree + plant + grass; impervious = building + road, route ...; other = others + sky
        self.assertEqual(buckets["vegetation_pct"], 47.4)
        self.assertEqual(buckets["impervious_pct"], 42.5)
        self.assertEqual(buckets["bare_pct"], 8.7)
        self.assertEqual(buckets["water_pct"], 0.0)
        self.assertEqual(buckets["other_pct"], 1.4)

    def test_school_buckets(self):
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
                    "lat": 33.4354,
                    "lon": -112.0913,
                    "elevation": 325.0,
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
        self.assertEqual(env["elevation_m"], 325.0)
        self.assertEqual(env["anchor_temperature_c"], 38.81)
        self.assertEqual(env["timezone"], "GMT-7")

    def test_utc_timestamps_converted_to_metadata_offset(self):
        ts = ["2025-09-20T19:00:00Z", "2025-09-20T21:00:00Z"]  # 12:00 and 14:00 at UTC-7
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
        # highest-score tie -> lowest tile id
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
        self.assertEqual(payload["data"]["result"]["download_link"], "https://cdn.example/x.pdf?X-Amz-Signature=abc")  # input untouched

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
            # seed a completed record and confirm it is reused with zero network access
            fortyguard.write_json_atomic(
                pipe.record_path("p", key),
                {"request_key": key, "product": "p", "endpoint": "/v1/heatmap", "request_body": body, "activity_id": "a1", "status": "Completed", "fetched_at": "t", "credits": 10, "response": {"data": {"status": "Completed", "result": {}}}},
            )
            out = pipe.fetch("p", "/v1/heatmap", body, credits=10)
            self.assertTrue(out.from_cache)
            self.assertFalse(out.posted)
            self.assertEqual(pipe.api_posts, 0)


class SpecTests(unittest.TestCase):
    def test_budget_ledger_is_exact(self):
        self.assertEqual(spec.TOTAL_BUDGET_CREDITS, 54540)
        self.assertEqual(spec.CREDITS, {"heatmap_snapshot": 4220, "heatmap_exceedance": 4220, "env_params": 2900, "satellite": 14400, "heat_intelligence": 8600})

    def test_satellite_sites_are_school_and_park_only(self):
        self.assertEqual([s["id"] for s in spec.SITES if s["has_satellite"]], ["bethune-elementary", "matthew-henson-park"])

    def test_snapshot_and_exceedance_request_bodies(self):
        snap = spec.heatmap_snapshot_body()
        self.assertEqual(snap["analytic_type"], "tcm")
        self.assertEqual(snap["granularity"], 100)
        self.assertEqual(snap["date_time"], {"start_date": "2025-09-20", "filter_type": 1, "start_time": "14:00"})
        ring = snap["polygon_aoi"]["features"][0]["geometry"]["coordinates"][0]
        self.assertEqual(ring[0], [-112.0925, 33.432])
        self.assertEqual(ring[1], [-112.0728, 33.432])
        self.assertEqual(ring[2], [-112.0728, 33.4415])
        self.assertEqual(ring[3], [-112.0925, 33.4415])
        self.assertEqual(ring[4], ring[0])
        exc = spec.heatmap_exceedance_body()
        self.assertEqual(exc["analytic_type"], "exceedance")
        self.assertEqual(exc["threshold"], 35)
        self.assertEqual(exc["direction"], "above")
        self.assertEqual(exc["date_time"], {"start_date": "2025-09-20", "filter_type": 3})

    def test_heat_intelligence_anchor_temperature_conversion(self):
        self.assertEqual(derive.anchor_temperature_f(38.81), 101.9)
        self.assertEqual(derive.anchor_temperature_f(37.77), 100.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
