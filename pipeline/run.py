"""Heat Brief PHX pipeline entrypoint.

Usage (from the repo root)::

    python pipeline/run.py                       # build/use cache, export the bundle
    python pipeline/run.py --offline             # never call the API (cache only)
    python pipeline/run.py --api-key-file PATH   # else FORTYGUARD_API_KEY_FILE or FORTYGUARD_API_KEY

Request flow (cache-first; a cached response is always reused):

    1. heatmap_snapshot   POST /v1/heatmap (TCM, 14:00 local)          4,220 credits
    2. heatmap_exceedance POST /v1/heatmap (exceedance > 35 °C)        4,220 credits  <- guardrail call
    3. env_params x3      POST /v1/env_params (school, park, transit)  2,900 each
    4. satellite x2       POST /v1/satellite  (school, park)          14,400 each
    5. heat_intelligence  POST /v1/heat_intelligence (anchor tile)     8,600
    ------------------------------------------------------------------------------
    Approved budget: exactly 54,540 credits. No other paid calls are made.

Exit codes: 0 full success; 2 guardrail stop (required call failed, nothing more
was spent); 3 bundle exported but the Heat Intelligence report failed; 4 bundle
validation failed.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PIPELINE_DIR = Path(__file__).resolve().parent
ROOT = PIPELINE_DIR.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import derive  # noqa: E402
import spec  # noqa: E402
from fortyguard import (  # noqa: E402
    BadRequestError,
    CacheMissError,
    FortyGuardClient,
    FortyGuardError,
    Pipeline,
    extract_result,
    fetch_heat_intelligence_report,
    request_key,
    resolve_api_key,
    utc_now_iso,
    write_bytes_atomic,
    write_json_atomic,
)

log = logging.getLogger("run")

RAW_DIR = ROOT / "data" / "raw"
DERIVED_DIR = ROOT / "data" / "derived"
PUBLIC_DATA_DIR = ROOT / "web" / "public" / "data"
PUBLIC_DOWNLOADS_DIR = ROOT / "web" / "public" / "downloads"
CANONICAL_BUNDLE = ROOT / spec.BUNDLE_CANONICAL_REL
PUBLIC_BUNDLE = ROOT / spec.BUNDLE_PUBLIC_REL
SUMMARY_PATH = ROOT / spec.SUMMARY_REL
PUBLIC_REPORT_PDF = ROOT / "web" / "public" / spec.REPORT_PUBLIC_URL.lstrip("/")


class GuardrailStop(RuntimeError):
    """A required API call failed or returned unusable data; stop before spending more credits."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, path)


def _prov_entry(record: dict, credits: int) -> dict:
    return {
        "activity_id": record.get("activity_id"),
        "credits": credits,
        "fetched_at": record.get("fetched_at"),
    }


def _credits_from_provenance(prov: dict) -> int:
    total = 0
    for key in ("heatmap_snapshot", "heatmap_exceedance", "heat_intelligence"):
        entry = prov.get(key)
        if isinstance(entry, dict):
            total += int(entry.get("credits") or 0)
    for key in ("env_params", "satellite"):
        for entry in prov.get(key) or []:
            total += int(entry.get("credits") or 0)
    return total


def _report_public_copy(report: dict | None) -> None:
    """Copy the cached report PDF to web/public/downloads when present."""
    if not report:
        return
    src = report.get("pdf_raw_path")
    if src and Path(src).is_file():
        PUBLIC_REPORT_PDF.parent.mkdir(parents=True, exist_ok=True)
        tmp = PUBLIC_REPORT_PDF.with_name(PUBLIC_REPORT_PDF.name + ".tmp")
        shutil.copyfile(src, tmp)
        os.replace(tmp, PUBLIC_REPORT_PDF)


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------
def step_snapshot(pipeline: Pipeline, args) -> dict:
    log.info("== Step 1/7: Snapshot heatmap (TCM, 14:00 local, 100 m tiles) ==")
    try:
        out = pipeline.fetch(
            "heatmap_snapshot",
            "/v1/heatmap",
            spec.heatmap_snapshot_body(),
            credits=spec.CREDITS["heatmap_snapshot"],
            poll_timeout=args.poll_timeout,
        )
    except FortyGuardError as exc:
        raise GuardrailStop(f"snapshot heatmap failed: {exc}") from None
    result = extract_result(out.record["response"])
    rows, diag = derive.parse_snapshot_heatmap(result)
    log.info(
        "snapshot: %d tiles; temperature property used: %s",
        len(rows),
        ", ".join(f"{k} x{v}" for k, v in diag["temperature_property"].items()),
    )
    return {"outcome": out, "record": out.record, "result": result, "rows": rows, "diag": diag}


def step_exceedance(pipeline: Pipeline, args) -> dict:
    log.info("== Step 2/7: Exceedance heatmap (hours strictly above 35 °C) ==")
    try:
        out = pipeline.fetch(
            "heatmap_exceedance",
            "/v1/heatmap",
            spec.heatmap_exceedance_body(),
            credits=spec.CREDITS["heatmap_exceedance"],
            poll_timeout=args.poll_timeout,
        )
    except FortyGuardError as exc:
        raise GuardrailStop(
            "exceedance heatmap failed "
            f"({exc}); per guardrail, stopping now before env_params, satellite and heat intelligence"
        ) from None
    result = extract_result(out.record["response"])
    rows, diag = derive.parse_exceedance_heatmap(result)
    log.info(
        "exceedance: %d tiles; units=%r; value property used: %s",
        len(rows),
        diag["units"],
        ", ".join(f"{k} x{v}" for k, v in diag["value_property"].items()),
    )
    return {"outcome": out, "record": out.record, "result": result, "rows": rows, "diag": diag}


def step_env_params(pipeline: Pipeline, args, site_locations: dict, temp_raw_by_id: dict) -> dict:
    log.info("== Step 3/7: Environmental parameters for %d Sites ==", len(spec.SITES))
    records: dict[str, dict] = {}
    env_by_site: dict[str, dict] = {}
    diags: dict[str, dict] = {}
    for site in spec.SITES:
        sid = site["id"]
        tile_id = site_locations[sid]["tile_id"]
        anchor_raw = float(temp_raw_by_id[tile_id])
        lat, lon = site["coordinates"]["lat"], site["coordinates"]["lon"]
        product = f"env_params_{sid}"
        body = spec.env_params_body(lat, lon, anchor_raw)
        try:
            try:
                out = pipeline.fetch(product, "/v1/env_params", body, credits=spec.CREDITS["env_params"], poll_timeout=args.poll_timeout)
            except BadRequestError as bad:
                log.warning(
                    "[%s] request without 'analysis' rejected (HTTP 400: %s); retrying with explicit analysis list %s",
                    product,
                    bad,
                    spec.ENV_PARAMS_FALLBACK_ANALYSIS,
                )
                body = spec.env_params_body(lat, lon, anchor_raw, analysis=spec.ENV_PARAMS_FALLBACK_ANALYSIS)
                out = pipeline.fetch(product, "/v1/env_params", body, credits=spec.CREDITS["env_params"], poll_timeout=args.poll_timeout)
        except FortyGuardError as exc:
            raise GuardrailStop(f"env_params failed for {sid}: {exc}") from None
        result = extract_result(out.record["response"])
        env, ediag = derive.parse_env_params(result, sid, anchor_raw)
        records[sid] = out.record
        env_by_site[sid] = env
        diags[sid] = ediag
        log.info(
            "env %s: anchor %.2f °C (tile %s); picked 14:00 entry idx %s (%s); apparent=%s wet_bulb=%s rh=%s aqi=%s ghi=%s elev=%s tz=%s",
            sid,
            anchor_raw,
            tile_id,
            ediag["picked_index"],
            ediag["pick_note"],
            env["apparent_temperature_c"],
            env["wet_bulb_temperature_c"],
            env["relative_humidity_percent"],
            env["air_quality_idx"],
            env["solar_irradiance_ghi_w_m2"],
            env["elevation_m"],
            env["timezone"],
        )
    return {"records": records, "env_by_site": env_by_site, "diags": diags}


def step_satellites(pipeline: Pipeline, args) -> dict:
    log.info("== Step 4/7: Satellite imagery + land cover (school, park) ==")
    records: dict[str, dict] = {}
    land_cover_by_site: dict[str, dict | None] = {s["id"]: None for s in spec.SITES}
    diags: dict[str, dict] = {}
    sat_dir = PUBLIC_DATA_DIR / "satellite"
    for site in spec.SITES:
        if not site["has_satellite"]:
            continue
        sid = site["id"]
        body = spec.satellite_body(site["coordinates"]["lat"], site["coordinates"]["lon"])
        product = f"satellite_{sid}"
        try:
            out = pipeline.fetch(product, "/v1/satellite", body, credits=spec.CREDITS["satellite"], poll_timeout=args.poll_timeout)
        except FortyGuardError as exc:
            raise GuardrailStop(f"satellite failed for {sid}: {exc}") from None
        parsed = derive.parse_satellite(extract_result(out.record["response"]), sid)
        records[sid] = out.record
        land_cover_by_site[sid] = parsed["land_cover"]
        diags[sid] = parsed["diagnostics"]
        img_path = sat_dir / f"{sid}.{parsed['ext']}"
        write_bytes_atomic(img_path, parsed["image_bytes"])
        other = img_path.with_suffix(".jpg" if parsed["ext"] == "png" else ".png")
        if other.exists():
            other.unlink()
        log.info(
            "satellite %s: %s image %.1f KB; segments=%s; buckets=%s; image_year=%s image_date=%s",
            sid,
            parsed["ext"],
            len(parsed["image_bytes"]) / 1024.0,
            parsed["land_cover"]["segments"],
            parsed["land_cover"]["buckets"],
            parsed["land_cover"]["image_year"],
            parsed["land_cover"]["image_date"],
        )
    return {"records": records, "land_cover_by_site": land_cover_by_site, "diags": diags}


def step_heat_intelligence(pipeline: Pipeline, args, tile_layer: dict) -> dict:
    log.info("== Step 5/7: Heat Intelligence report (anchored at highest-score tile centroid) ==")
    anchor_tile = derive.pick_anchor_tile(tile_layer["tiles"])
    anchor_lat = round(anchor_tile["centroid"]["lat"], 6)
    anchor_lon = round(anchor_tile["centroid"]["lon"], 6)
    anchor_temp_f = derive.anchor_temperature_f(anchor_tile["snapshot_temp_c"])
    body = spec.heat_intelligence_body(anchor_lat, anchor_lon, anchor_temp_f)
    key = request_key("/v1/heat_intelligence", body)
    pdf_raw = RAW_DIR / "heat_intelligence" / f"{key}.pdf"
    log.info(
        "anchor: tile %s (score %.1f, %s) at lat %.6f, lon %.6f; %.2f °C = %.1f °F",
        anchor_tile["id"],
        anchor_tile["severity_score"],
        anchor_tile["severity_band"],
        anchor_lat,
        anchor_lon,
        anchor_tile["snapshot_temp_c"],
        anchor_temp_f,
    )
    info: dict[str, Any] = {
        "anchor": {"tile_id": anchor_tile["id"], "lat": anchor_lat, "lon": anchor_lon, "temp_f": anchor_temp_f},
        "key": key,
        "pdf_raw_path": str(pdf_raw),
        "record": None,
        "error": None,
        "from_cache": None,
    }
    try:
        out = fetch_heat_intelligence_report(
            pipeline,
            body,
            credits=spec.CREDITS["heat_intelligence"],
            pdf_path=pdf_raw,
            poll_timeout=args.report_timeout,
        )
        info["record"] = out.record
        info["from_cache"] = out.from_cache
    except FortyGuardError as exc:
        info["error"] = str(exc)
        log.error("Heat Intelligence report did not complete: %s", exc)
        log.error("Exporting the bundle WITHOUT heat_intelligence; earlier cached calls stay reusable and a rerun will not repeat them.")
    return info


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def build_summary(
    bundle: dict,
    *,
    tile_layer: dict,
    site_locations: dict,
    sat_diags: dict,
    report_info: dict,
    files_written: list[str],
) -> dict:
    meta = bundle["meta"]
    tiles = bundle["tiles"]
    zones = bundle["zones"]
    tiles_by_id = {t["id"]: t for t in tiles}
    report_pdf = PUBLIC_REPORT_PDF if PUBLIC_REPORT_PDF.is_file() else None
    return {
        "product": meta["product"],
        "schema_version": meta["schema_version"],
        "generated_at": meta["generated_at"],
        "study_date": meta["study_date"],
        "credits_spent": meta["credits_spent"],
        "tile_count": len(tiles),
        "tile_area_km2": tile_layer["diagnostics"]["tile_area_km2"],
        "snapshot_temp_c_range": [tile_layer["diagnostics"]["snapshot_temp_c"]["min"], tile_layer["diagnostics"]["snapshot_temp_c"]["max"]],
        "exceedance_hours_range": [tile_layer["diagnostics"]["exceedance_hours"]["min"], tile_layer["diagnostics"]["exceedance_hours"]["max"]],
        "severity_score_range": [tile_layer["diagnostics"]["severity_score"]["min"], tile_layer["diagnostics"]["severity_score"]["max"]],
        "bands": tile_layer["diagnostics"]["bands"],
        "collapsed_features": tile_layer["diagnostics"]["collapsed"],
        "distinct_clusters": tile_layer["diagnostics"]["zone_diag"]["distinct_clusters"],
        "zones": [
            {"id": z["id"], "label": z["label"], "tile_count": z["tile_count"], "mean_severity_score": z["mean_severity_score"]}
            for z in zones
        ],
        "sites": [
            {
                "id": s["id"],
                "tile_id": s["tile_id"],
                "tile_match_method": site_locations[s["id"]]["method"],
                "tile_match_distance_m": site_locations[s["id"]]["distance_m"],
                "severity_score": s["severity_score"],
                "severity_band": s["severity_band"],
                "zone_id": s["zone_id"],
                "zone_label": s["zone_label"],
                "snapshot_temp_c": s["snapshot_temp_c"],
                "exceedance_hours": s["exceedance_hours"],
                "env": s["env"],
                "land_cover_buckets": (s["land_cover"] or {}).get("buckets") if s["land_cover"] else None,
            }
            for s in bundle["sites"]
        ],
        "heat_intelligence": {
            "anchor": report_info["anchor"],
            "status": "ok" if report_info["record"] is not None else "failed",
            "error": report_info["error"],
            "pdf_path": str(PUBLIC_REPORT_PDF.relative_to(ROOT)).replace("\\", "/") if report_pdf else None,
            "pdf_bytes": report_pdf.stat().st_size if report_pdf else None,
        },
        "satellite_images": {
            sid: {
                "path": f"web/public/data/satellite/{sid}.{d['image_ext']}",
                "bytes": d["image_bytes"],
                "sha256": d["image_sha256"],
                "dimensions": d["image_dimensions"],
            }
            for sid, d in sat_diags.items()
        },
        "provenance": meta["provenance"],
        "files_written": files_written,
    }


def export_all(
    *,
    snap: dict,
    exc: dict,
    tile_layer: dict,
    site_locations: dict,
    site_match_diags: dict,
    env: dict,
    sat: dict,
    report_info: dict,
) -> tuple[dict, list[str], dict]:
    log.info("== Step 6/7: Export bundle ==")
    provenance = {
        "heatmap_snapshot": _prov_entry(snap["record"], spec.CREDITS["heatmap_snapshot"]),
        "heatmap_exceedance": _prov_entry(exc["record"], spec.CREDITS["heatmap_exceedance"]),
        "env_params": [
            {"site_id": s["id"], **_prov_entry(env["records"][s["id"]], spec.CREDITS["env_params"])} for s in spec.SITES
        ],
        "satellite": [
            {"site_id": s["id"], **_prov_entry(sat["records"][s["id"]], spec.CREDITS["satellite"])}
            for s in spec.SITES
            if s["has_satellite"]
        ],
        "heat_intelligence": (
            _prov_entry(report_info["record"], spec.CREDITS["heat_intelligence"]) if report_info["record"] else None
        ),
    }
    credits_spent = _credits_from_provenance(provenance)

    heat_intel_block = None
    if report_info["record"] is not None:
        anchor = report_info["anchor"]
        heat_intel_block = {
            "anchor": anchor,
            "summary": (
                f"FortyGuard Heat Intelligence Report generated for the centroid of the highest-score tile (tile {anchor['tile_id']}) "
                f"on the {spec.STUDY_DATE} Study Date at an anchor temperature of {anchor['temp_f']} \u00b0F, covering the environmental "
                "and urban analyses. Narrative context only; not an input to the Heat Severity Score, bands or zones."
            ),
        }

    extra_limitations = derive.dynamic_limitations(tile_layer, site_locations)
    bundle = derive.build_bundle(
        generated_at=utc_now_iso(),
        tile_layer=tile_layer,
        site_locations=site_locations,
        env_by_site=env["env_by_site"],
        land_cover_by_site=sat["land_cover_by_site"],
        heat_intelligence=heat_intel_block,
        provenance=provenance,
        credits_spent=credits_spent,
        extra_limitations=extra_limitations,
    )

    text = json.dumps(bundle, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    _write_text_atomic(CANONICAL_BUNDLE, text)
    _write_text_atomic(PUBLIC_BUNDLE, text)
    files_written = [
        str(CANONICAL_BUNDLE.relative_to(ROOT)).replace("\\", "/"),
        str(PUBLIC_BUNDLE.relative_to(ROOT)).replace("\\", "/"),
    ]
    for site in spec.SITES:
        if site["id"] in sat["diags"]:
            files_written.append(
                f"web/public/data/satellite/{site['id']}.{sat['diags'][site['id']]['image_ext']}"
            )
    if report_info["record"] is not None:
        _report_public_copy(report_info)
        files_written.append(str(PUBLIC_REPORT_PDF.relative_to(ROOT)).replace("\\", "/"))
        files_written.append(str(Path(report_info["pdf_raw_path"]).relative_to(ROOT)).replace("\\", "/"))
    files_written.append(str(Path(spec.SUMMARY_REL).as_posix()))

    summary = build_summary(
        bundle,
        tile_layer=tile_layer,
        site_locations=site_locations,
        sat_diags=sat["diags"],
        report_info=report_info,
        files_written=files_written,
    )
    write_json_atomic(SUMMARY_PATH, summary)
    return bundle, files_written, summary


def print_summary(bundle: dict, tile_layer: dict, site_locations: dict, files_written: list[str], pipeline: Pipeline) -> None:
    meta = bundle["meta"]
    d = tile_layer["diagnostics"]
    print("")
    print("=" * 78)
    print("HEAT BRIEF PHX - RUN SUMMARY")
    print("=" * 78)
    print(f"Generated at        : {meta['generated_at']}   Study date: {meta['study_date']}   Snapshot: {meta['snapshot_time_local']} local")
    print(f"Credits spent       : {meta['credits_spent']} (approved budget {spec.TOTAL_BUDGET_CREDITS})   Paid POSTs this run: {pipeline.api_posts}")
    print(f"Tiles               : {d['n_tiles']} covering ~{d['tile_area_km2']} km2 (AOI ~{spec.AOI['approximate_area_km2']} km2)")
    print(f"  Snapshot temp     : {d['snapshot_temp_c']['min']} .. {d['snapshot_temp_c']['max']} C ({d['snapshot_temp_c']['distinct']} distinct)")
    print(f"  Exceedance hours  : {d['exceedance_hours']['min']} .. {d['exceedance_hours']['max']} h ({d['exceedance_hours']['distinct']} distinct)")
    print(f"  Severity score    : {d['severity_score']['min']} .. {d['severity_score']['max']} ({d['severity_score']['distinct']} distinct); bands: {d['bands']}")
    print(f"  KMeans clusters   : {d['zone_diag']['distinct_clusters']} populated of 4; collapsed={d['collapsed']}")
    print("Zones:")
    for z in bundle["zones"]:
        print(f"  [{z['id']}] {z['label']:<19} tiles={z['tile_count']:<4} mean_score={z['mean_severity_score']} mean_temp={z['mean_snapshot_temp_c']} mean_exc={z['mean_exceedance_hours']} range={z['min_severity_score']}..{z['max_severity_score']}")
    print("Sites:")
    for s in bundle["sites"]:
        loc = site_locations[s["id"]]
        e = s["env"]
        print(f"  {s['id']} ({s['role']}): tile={s['tile_id']} via {loc['method']}" + (f" (~{loc['distance_m']} m)" if loc["method"] != "point_in_polygon" else ""))
        print(f"      score={s['severity_score']} ({s['severity_band']}) zone={s['zone_id']} '{s['zone_label']}' temp={s['snapshot_temp_c']} C exc={s['exceedance_hours']} h")
        print(f"      env: anchor={e['anchor_temperature_c']} apparent={e['apparent_temperature_c']} wet_bulb={e['wet_bulb_temperature_c']} rh={e['relative_humidity_percent']} aqi={e['air_quality_idx']} ghi={e['solar_irradiance_ghi_w_m2']} elev={e['elevation_m']} tz={e['timezone']}")
        lc = s["land_cover"]
        if lc:
            b = lc["buckets"]
            print(f"      land_cover: {lc['image_url']} year={lc['image_year']} date={lc['image_date']} buckets={b}")
        else:
            print("      land_cover: null")
    hi = bundle["heat_intelligence"]
    if hi:
        print(f"Heat Intelligence   : anchor tile {hi['anchor_tile_id']} @ ({hi['anchor_coordinates']['lat']}, {hi['anchor_coordinates']['lon']}), {hi['anchor_snapshot_temp_f']} F, analyses={hi['analyses']}, pdf={hi['pdf_url']}")
    else:
        print("Heat Intelligence   : NOT INCLUDED (report call failed; see errors above)")
    prov = meta["provenance"]
    print("Activity IDs / credits:")
    print(f"  heatmap_snapshot  : {prov['heatmap_snapshot']['activity_id']}  ({prov['heatmap_snapshot']['credits']})")
    print(f"  heatmap_exceedance: {prov['heatmap_exceedance']['activity_id']}  ({prov['heatmap_exceedance']['credits']})")
    for e in prov["env_params"]:
        print(f"  env_params {e['site_id']:<24}: {e['activity_id']}  ({e['credits']})")
    for e in prov["satellite"]:
        print(f"  satellite  {e['site_id']:<24}: {e['activity_id']}  ({e['credits']})")
    hip = prov.get("heat_intelligence")
    print(f"  heat_intelligence : {hip['activity_id'] if hip else None}  ({hip['credits'] if hip else 0})")
    print("Files written:")
    for f in files_written:
        print(f"  {f}")
    extra = len(meta["limitations"]) - len(spec.LIMITATIONS)
    if extra > 0:
        print("Data-derived caveats appended to meta.limitations:")
        for line in meta["limitations"][len(spec.LIMITATIONS):]:
            print(f"  - {line}")
    print("=" * 78)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run(args) -> int:
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    api_key = resolve_api_key(args.api_key_file)
    client = FortyGuardClient(api_key) if api_key else None
    if client is None:
        log.info(
            "No API key configured (FORTYGUARD_API_KEY, --api-key-file or FORTYGUARD_API_KEY_FILE); "
            "cached responses can be reused but a cache miss will fail"
        )
    pipeline = Pipeline(RAW_DIR, client, offline=args.offline, poll_interval=args.poll_interval)

    snap = step_snapshot(pipeline, args)
    snap_layer = [{"id": r["tile_id"], "geometry": r["geometry"], "centroid": r["centroid"]} for r in snap["rows"]]
    temp_raw_by_id = {r["tile_id"]: r["temp_raw"] for r in snap["rows"]}
    site_locations = {s["id"]: derive.locate_site_tile(s, snap_layer) for s in spec.SITES}
    for s in spec.SITES:
        loc = site_locations[s["id"]]
        log.info(
            "site %s -> tile %s (%s%s), snapshot temp raw=%s C",
            s["id"],
            loc["tile_id"],
            loc["method"],
            f", ~{loc['distance_m']:.0f} m" if loc["method"] != "point_in_polygon" else "",
            temp_raw_by_id[loc["tile_id"]],
        )

    exc = step_exceedance(pipeline, args)
    try:
        tile_layer = derive.build_tile_layer(snap["result"], exc["result"])
    except FortyGuardError as err:
        raise GuardrailStop(f"heatmap data anomaly: {err}") from None
    d = tile_layer["diagnostics"]
    log.info(
        "tile layer: %d tiles; snapshot %s..%s C (%d distinct); exceedance %s..%s h (%d distinct); score %s..%s; bands=%s; zone tile counts=%s",
        d["n_tiles"],
        d["snapshot_temp_c"]["min"],
        d["snapshot_temp_c"]["max"],
        d["snapshot_temp_c"]["distinct"],
        d["exceedance_hours"]["min"],
        d["exceedance_hours"]["max"],
        d["exceedance_hours"]["distinct"],
        d["severity_score"]["min"],
        d["severity_score"]["max"],
        d["bands"],
        d["zones"],
    )
    if d["collapsed"]:
        log.warning(
            "COVERAGE NOTE: every tile carries the same catalog-cell values (snapshot %s C, exceedance %s h); "
            "scores, bands and zones are therefore uniform (populated clusters: %s). Documented in meta.limitations.",
            d["snapshot_temp_c"]["min"],
            d["exceedance_hours"]["min"],
            d["zone_diag"]["distinct_clusters"],
        )

    env = step_env_params(pipeline, args, site_locations, temp_raw_by_id)
    sat = step_satellites(pipeline, args)
    report_info = step_heat_intelligence(pipeline, args, tile_layer)

    bundle, files_written, _summary = export_all(
        snap=snap,
        exc=exc,
        tile_layer=tile_layer,
        site_locations=site_locations,
        site_match_diags={},
        env=env,
        sat=sat,
        report_info=report_info,
    )

    log.info("== Step 7/7: Verify bundle ==")
    expect_report = report_info["record"] is not None
    issues = derive.validate_bundle(bundle, ROOT, expect_report=expect_report)
    if CANONICAL_BUNDLE.read_bytes() != PUBLIC_BUNDLE.read_bytes():
        issues.append("web/public copy differs from data/derived canonical bundle")
    if issues:
        for issue in issues:
            log.error("VALIDATION: %s", issue)
        print(f"VALIDATION FAILED with {len(issues)} issue(s); see log above.")
        return 4
    log.info("bundle validation passed (%d tiles, %d zones, %d sites, report=%s)", len(bundle["tiles"]), len(bundle["zones"]), len(bundle["sites"]), expect_report)
    print_summary(bundle, tile_layer, site_locations, files_written, pipeline)
    if report_info["error"]:
        print("")
        print("NOTE: Heat Intelligence report failed; bundle exported without it. Earlier calls are cached and will not be re-charged.")
        return 3
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Heat Brief PHX cache-first data pipeline")
    parser.add_argument("--api-key-file", default=None, help="Path to a file containing the FortyGuard API key (never logged)")
    parser.add_argument("--offline", action="store_true", help="Never call the API; fail on any cache miss")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="Seconds between status polls (default 5)")
    parser.add_argument("--poll-timeout", type=float, default=600.0, help="Seconds to wait for heatmap/env_params/satellite tasks (default 600)")
    parser.add_argument("--report-timeout", type=float, default=900.0, help="Seconds to wait for the Heat Intelligence report (default 900)")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return run(args)
    except GuardrailStop as exc:
        logging.getLogger("run").error("GUARDRAIL STOP: %s", exc)
        logging.getLogger("run").error("No further paid calls were made. Cached responses are kept in data/raw.")
        print(f"GUARDRAIL STOP: {exc}")
        return 2
    except CacheMissError as exc:
        logging.getLogger("run").error("CACHE MISS (offline): %s", exc)
        print(f"CACHE MISS (offline): {exc}")
        return 2
    except FortyGuardError as exc:
        logging.getLogger("run").error("PIPELINE ERROR: %s", exc)
        print(f"PIPELINE ERROR: {exc}")
        return 5


if __name__ == "__main__":
    raise SystemExit(main())
