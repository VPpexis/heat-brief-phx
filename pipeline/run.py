"""Heat Brief PHX pipeline entrypoint (schema v2.0).

Usage (from the repo root)::

    python pipeline/run.py                       # build/use cache, export the bundle
    python pipeline/run.py --offline             # never call the API (cache only)
    python pipeline/run.py --api-key-file PATH   # else FORTYGUARD_API_KEY_FILE or FORTYGUARD_API_KEY

Request flow (cache-first; a cached response is always reused):

    1. heatmaps x3 dates  POST /v1/heatmap           6 x 4,220 = 25,320 credits
       (2023-09-20, 2024-09-20, 2025-09-20; Snapshot TCM + Exceedance)
    2. env_params x3      POST /v1/env_params        3 x 2,900 =  8,700 credits
       (primary 2025-09-20 14:00; anchor = containing 2025 tile's Snapshot °C)
    3. satellite x3       POST /v1/satellite         3 x 14,400 = 43,200 credits
       (primary 2025-09-20; one per Site; a failed Site gets land_cover null)
    4. heat_intelligence  POST /v1/heat_intelligence 1 x 8,600 =  8,600 credits
       (anchor = highest-score tile of the primary 2025-09-20 observation)
    ------------------------------------------------------------------------------
    Approved new spend: exactly 85,820 credits. No other paid calls are made.

Exit codes: 0 full success; 2 guardrail stop (required call failed, nothing more
was spent); 3 bundle exported but the Heat Intelligence report failed; 4 bundle
validation failed; 5 unexpected pipeline error.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
from pathlib import Path
from typing import Any

PIPELINE_DIR = Path(__file__).resolve().parent
ROOT = PIPELINE_DIR.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import derive  # noqa: E402
import spec  # noqa: E402
from fortyguard import (  # noqa: E402
    AmbiguousSubmitError,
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
    for entry in prov.get("heatmaps") or []:
        for key in ("snapshot", "exceedance"):
            p = entry.get(key)
            if isinstance(p, dict):
                total += int(p.get("credits") or 0)
    for key in ("env_params", "satellite"):
        for entry in prov.get(key) or []:
            total += int(entry.get("credits") or 0)
    hi = prov.get("heat_intelligence")
    if isinstance(hi, dict):
        total += int(hi.get("credits") or 0)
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
def _fetch_heatmap(pipeline: Pipeline, args, study_date: str, kind: str) -> dict:
    if kind == "snapshot":
        product, credits = "heatmap_snapshot", spec.CREDITS["heatmap_snapshot"]
        body = spec.heatmap_snapshot_body(study_date)
    else:
        product, credits = "heatmap_exceedance", spec.CREDITS["heatmap_exceedance"]
        body = spec.heatmap_exceedance_body(study_date)
    try:
        out = pipeline.fetch(
            product,
            "/v1/heatmap",
            body,
            credits=credits,
            poll_timeout=args.heatmap_timeout,
        )
    except FortyGuardError as exc:
        raise GuardrailStop(
            f"{kind} heatmap {study_date} failed ({exc}); per guardrail, stopping now before any further paid calls"
        ) from None
    result = extract_result(out.record["response"])
    return {"outcome": out, "record": out.record, "result": result}


def step_heatmaps(pipeline: Pipeline, args) -> list[dict]:
    log.info("== Step 1/5: Heatmaps for %d Study Dates (Snapshot + Exceedance) ==", len(spec.STUDY_DATES))
    observations: list[dict] = []
    for i, date in enumerate(spec.STUDY_DATES, 1):
        log.info("-- Study Date %s (%d/%d): Snapshot heatmap (TCM, 14:00 local, 100 m tiles) --", date, i, len(spec.STUDY_DATES))
        snap = _fetch_heatmap(pipeline, args, date, "snapshot")
        try:
            srows, sdiag = derive.parse_snapshot_heatmap(snap["result"])
        except FortyGuardError as exc:
            raise GuardrailStop(f"snapshot heatmap {date} unusable ({exc}); stopping before further paid calls") from None
        log.info(
            "snapshot %s: %d tiles; temperature property used: %s",
            date,
            len(srows),
            ", ".join(f"{k} x{v}" for k, v in sdiag["temperature_property"].items()),
        )

        log.info("-- Study Date %s (%d/%d): Exceedance heatmap (hours strictly above 35 °C) --", date, i, len(spec.STUDY_DATES))
        exc = _fetch_heatmap(pipeline, args, date, "exceedance")
        try:
            erows, ediag = derive.parse_exceedance_heatmap(exc["result"])
        except FortyGuardError as err:
            raise GuardrailStop(f"exceedance heatmap {date} unusable ({err}); stopping before further paid calls") from None
        log.info(
            "exceedance %s: %d tiles; units=%r; value property used: %s",
            date,
            len(erows),
            ediag["units"],
            ", ".join(f"{k} x{v}" for k, v in ediag["value_property"].items()),
        )

        try:
            tile_layer = derive.build_tile_layer(snap["result"], exc["result"])
        except FortyGuardError as err:
            raise GuardrailStop(f"heatmap data anomaly for {date} ({err}); stopping before further paid calls") from None
        d = tile_layer["diagnostics"]
        log.info(
            "tile layer %s: %d tiles (~%s km²); snapshot %s..%s °C (%d distinct); exceedance %s..%s h (%d distinct); "
            "score %s..%s (%d distinct); bands=%s; zone tile counts=%s",
            date,
            d["n_tiles"],
            d["tile_area_km2"],
            d["snapshot_temp_c"]["min"],
            d["snapshot_temp_c"]["max"],
            d["snapshot_temp_c"]["distinct"],
            d["exceedance_hours"]["min"],
            d["exceedance_hours"]["max"],
            d["exceedance_hours"]["distinct"],
            d["severity_score"]["min"],
            d["severity_score"]["max"],
            d["severity_score"]["distinct"],
            d["bands"],
            d["zones"],
        )
        if d["collapsed"]:
            log.warning(
                "COVERAGE NOTE (%s): every tile carries the same catalog-cell values (snapshot %s °C, exceedance %s h); "
                "scores, bands and zones are therefore uniform (populated clusters: %s). Documented in meta.limitations.",
                date,
                d["snapshot_temp_c"]["min"],
                d["exceedance_hours"]["min"],
                d["zone_diag"]["distinct_clusters"],
            )
        observations.append(
            {
                "study_date": date,
                "snap_record": snap["record"],
                "exc_record": exc["record"],
                "tile_layer": tile_layer,
            }
        )
    return observations


def compute_site_locations(observations: list[dict]) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for obs in observations:
        date = obs["study_date"]
        out[date] = {s["id"]: derive.locate_site_tile(s, obs["tile_layer"]["tiles"]) for s in spec.SITES}
    return out


def log_site_locations(observations: list[dict], site_locations_by_date: dict[str, dict[str, dict]]) -> None:
    for obs in observations:
        date = obs["study_date"]
        tiles_by_id = {t["id"]: t for t in obs["tile_layer"]["tiles"]}
        for s in spec.SITES:
            loc = site_locations_by_date[date][s["id"]]
            t = tiles_by_id[loc["tile_id"]]
            log.info(
                "site %s [%s] -> tile %s (%s%s), snapshot %s °C, exceedance %s h, score %s (%s), zone %s",
                s["id"],
                date,
                loc["tile_id"],
                loc["method"],
                f", ~{loc['distance_m']:.0f} m" if loc["method"] != "point_in_polygon" else "",
                t["snapshot_temp_c"],
                t["exceedance_hours"],
                t["severity_score"],
                t["severity_band"],
                t["zone_id"],
            )


def step_env_params(
    pipeline: Pipeline,
    args,
    primary_tiles_by_id: dict[str, dict],
    primary_locations: dict[str, dict],
) -> dict:
    log.info("== Step 2/5: Environmental parameters for %d Sites (primary Study Date %s) ==", len(spec.SITES), spec.STUDY_DATE)
    records: dict[str, dict] = {}
    env_by_site: dict[str, dict] = {}
    diags: dict[str, dict] = {}
    for site in spec.SITES:
        sid = site["id"]
        tile_id = primary_locations[sid]["tile_id"]
        anchor_raw = float(primary_tiles_by_id[tile_id]["snapshot_temp_c"])
        lat, lon = site["coordinates"]["lat"], site["coordinates"]["lon"]
        product = f"env_params_{sid}"
        body = spec.env_params_body(lat, lon, anchor_raw)
        try:
            try:
                out = pipeline.fetch(
                    product,
                    "/v1/env_params",
                    body,
                    credits=spec.CREDITS["env_params"],
                    poll_timeout=args.env_timeout,
                )
            except BadRequestError as bad:
                log.warning(
                    "[%s] request without 'analysis' rejected (HTTP 400: %s); retrying with explicit analysis list %s",
                    product,
                    bad,
                    spec.ENV_PARAMS_FALLBACK_ANALYSIS,
                )
                body = spec.env_params_body(lat, lon, anchor_raw, analysis=spec.ENV_PARAMS_FALLBACK_ANALYSIS)
                out = pipeline.fetch(
                    product,
                    "/v1/env_params",
                    body,
                    credits=spec.CREDITS["env_params"],
                    poll_timeout=args.env_timeout,
                )
        except FortyGuardError as exc:
            raise GuardrailStop(f"env_params failed for {sid} ({exc}); stopping before satellite and report calls") from None
        result = extract_result(out.record["response"])
        try:
            env, ediag = derive.parse_env_params(result, sid, anchor_raw)
        except FortyGuardError as exc:
            raise GuardrailStop(f"env_params response for {sid} unusable ({exc}); stopping before satellite and report calls") from None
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
    log.info("== Step 3/5: Satellite imagery + land cover for %d Sites (primary %s) ==", len(spec.SITES), spec.STUDY_DATE)
    records: dict[str, dict] = {}
    land_cover_by_site: dict[str, dict | None] = {s["id"]: None for s in spec.SITES}
    diags: dict[str, dict] = {}
    failures: dict[str, str] = {}
    sat_dir = PUBLIC_DATA_DIR / "satellite"
    sat_dir.mkdir(parents=True, exist_ok=True)
    for site in spec.SITES:
        sid = site["id"]
        body = spec.satellite_body(site["coordinates"]["lat"], site["coordinates"]["lon"])
        product = f"satellite_{sid}"
        try:
            out = pipeline.fetch(
                product,
                "/v1/satellite",
                body,
                credits=spec.CREDITS["satellite"],
                poll_timeout=args.satellite_timeout,
            )
        except AmbiguousSubmitError as exc:
            raise GuardrailStop(f"satellite submit outcome for {sid} is ambiguous ({exc}); stopping without retry") from None
        except CacheMissError:
            raise
        except FortyGuardError as exc:
            failures[sid] = "API request failed"
            log.error(
                "satellite %s failed (%s) -- setting land_cover=null and continuing with remaining planned Sites; no extra calls",
                sid,
                exc,
            )
            continue
        records[sid] = out.record
        try:
            parsed = derive.parse_satellite(extract_result(out.record["response"]), sid)
        except FortyGuardError as exc:
            failures[sid] = "response unusable"
            log.error(
                "satellite %s response unusable (%s) -- setting land_cover=null and continuing with remaining planned Sites; no extra calls",
                sid,
                exc,
            )
            continue
        img_path = sat_dir / f"{sid}.{parsed['ext']}"
        write_bytes_atomic(img_path, parsed["image_bytes"])
        other = img_path.with_suffix(".jpg" if parsed["ext"] == "png" else ".png")
        if other.exists():
            other.unlink()
        land_cover_by_site[sid] = parsed["land_cover"]
        diags[sid] = parsed["diagnostics"]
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
    return {
        "records": records,
        "land_cover_by_site": land_cover_by_site,
        "diags": diags,
        "failures": failures,
    }


def step_heat_intelligence(pipeline: Pipeline, args, primary_tile_layer: dict) -> dict:
    log.info("== Step 4/5: Heat Intelligence report (primary %s highest-score tile centroid) ==", spec.STUDY_DATE)
    anchor_tile = derive.pick_anchor_tile(primary_tile_layer["tiles"])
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
        log.error(
            "Exporting the bundle WITHOUT heat_intelligence; earlier cached calls stay reusable and a rerun will not repeat them."
        )
    return info


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def build_summary(
    bundle: dict,
    *,
    observations: list[dict],
    site_locations_by_date: dict[str, dict[str, dict]],
    sat: dict,
    report_info: dict,
    files_written: list[str],
) -> dict:
    meta = bundle["meta"]
    primary_obs = next(o for o in observations if o["study_date"] == spec.STUDY_DATE)
    primary_diag = primary_obs["tile_layer"]["diagnostics"]
    report_pdf = PUBLIC_REPORT_PDF if PUBLIC_REPORT_PDF.is_file() else None
    observations_summary = []
    for obs in observations:
        tl = obs["tile_layer"]
        d = tl["diagnostics"]
        observations_summary.append(
            {
                "study_date": obs["study_date"],
                "label": spec.STUDY_DATE_LABELS[obs["study_date"]],
                "tile_count": d["n_tiles"],
                "tile_area_km2": d["tile_area_km2"],
                "snapshot_temp_c_range": [d["snapshot_temp_c"]["min"], d["snapshot_temp_c"]["max"]],
                "exceedance_hours_range": [d["exceedance_hours"]["min"], d["exceedance_hours"]["max"]],
                "severity_score_range": [d["severity_score"]["min"], d["severity_score"]["max"]],
                "bands": d["bands"],
                "collapsed_features": d["collapsed"],
                "distinct_clusters": d["zone_diag"]["distinct_clusters"],
                "snapshot_temperature_property": d["snapshot"]["temperature_property"],
                "exceedance_value_property": d["exceedance"]["value_property"],
                "exceedance_units": d["exceedance"]["units"],
                "zones": [
                    {
                        "id": z["id"],
                        "label": z["label"],
                        "tile_count": z["tile_count"],
                        "mean_severity_score": z["mean_severity_score"],
                        "mean_snapshot_temp_c": z["mean_snapshot_temp_c"],
                        "mean_exceedance_hours": z["mean_exceedance_hours"],
                        "min_severity_score": z["min_severity_score"],
                        "max_severity_score": z["max_severity_score"],
                    }
                    for z in tl["zones"]
                ],
            }
        )
    sites_summary = []
    for s in bundle["sites"]:
        sid = s["id"]
        sites_summary.append(
            {
                "id": sid,
                "name": s["name"],
                "role": s["role"],
                "tile_by_date": {
                    date: {
                        "tile_id": site_locations_by_date[date][sid]["tile_id"],
                        "tile_match_method": site_locations_by_date[date][sid]["method"],
                        "tile_match_distance_m": site_locations_by_date[date][sid]["distance_m"],
                    }
                    for date in spec.STUDY_DATES
                },
                "by_date": s["by_date"],
                "env": s["env"],
                "land_cover_image_url": (s["land_cover"] or {}).get("image_url"),
                "land_cover_buckets": (s["land_cover"] or {}).get("buckets"),
            }
        )
    return {
        "product": meta["product"],
        "schema_version": meta["schema_version"],
        "generated_at": meta["generated_at"],
        "study_date": meta["study_date"],
        "available_dates": meta["available_dates"],
        "credits_spent": meta["credits_spent"],
        "prior_credits_spent": meta["prior_credits_spent"],
        "total_credits_spent": meta["total_credits_spent"],
        "tile_count": primary_diag["n_tiles"],
        "tile_area_km2": primary_diag["tile_area_km2"],
        "snapshot_temp_c_range": [primary_diag["snapshot_temp_c"]["min"], primary_diag["snapshot_temp_c"]["max"]],
        "exceedance_hours_range": [primary_diag["exceedance_hours"]["min"], primary_diag["exceedance_hours"]["max"]],
        "severity_score_range": [primary_diag["severity_score"]["min"], primary_diag["severity_score"]["max"]],
        "bands": primary_diag["bands"],
        "collapsed_features": primary_diag["collapsed"],
        "distinct_clusters": primary_diag["zone_diag"]["distinct_clusters"],
        "zones": [
            {"id": z["id"], "label": z["label"], "tile_count": z["tile_count"], "mean_severity_score": z["mean_severity_score"]}
            for z in bundle["zones"]
        ],
        "observations": observations_summary,
        "sites": sites_summary,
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
            for sid, d in sat["diags"].items()
        },
        "satellite_failures": dict(sat.get("failures") or {}),
        "provenance": meta["provenance"],
        "files_written": files_written,
    }


def export_all(
    *,
    observations: list[dict],
    site_locations_by_date: dict[str, dict[str, dict]],
    env: dict,
    sat: dict,
    report_info: dict,
) -> tuple[dict, list[str], dict]:
    log.info("== Step 5/5: Export bundle ==")
    provenance = {
        "heatmaps": [
            {
                "study_date": obs["study_date"],
                "snapshot": _prov_entry(obs["snap_record"], spec.CREDITS["heatmap_snapshot"]),
                "exceedance": _prov_entry(obs["exc_record"], spec.CREDITS["heatmap_exceedance"]),
            }
            for obs in observations
        ],
        "env_params": [
            {"site_id": s["id"], **_prov_entry(env["records"][s["id"]], spec.CREDITS["env_params"])}
            for s in spec.SITES
        ],
        "satellite": [
            {"site_id": s["id"], **_prov_entry(sat["records"][s["id"]], spec.CREDITS["satellite"])}
            for s in spec.SITES
            if s["id"] in sat["records"]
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
                f"of the {spec.STUDY_DATE} Study Date at an anchor temperature of {anchor['temp_f']} \u00b0F, covering the environmental "
                "and urban analyses. Narrative context only; not an input to the Heat Severity Score, bands or zones."
            ),
        }

    extra_limitations = derive.dynamic_limitations(
        observations,
        site_locations_by_date,
        satellite_failures=sat.get("failures") or None,
        land_cover_by_site=sat["land_cover_by_site"],
    )
    bundle = derive.build_bundle(
        generated_at=utc_now_iso(),
        observations=observations,
        site_locations_by_date=site_locations_by_date,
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
            files_written.append(f"web/public/data/satellite/{site['id']}.{sat['diags'][site['id']]['image_ext']}")

    # Legacy public satellite images are superseded by the v2 Site assets; the
    # legacy raw responses remain in data/raw for audit.
    sat_dir = PUBLIC_DATA_DIR / "satellite"
    for legacy_name in spec.LEGACY_PUBLIC_SATELLITE_FILES:
        legacy_path = sat_dir / legacy_name
        if legacy_path.exists():
            legacy_path.unlink()
            log.info("removed legacy public satellite image %s (legacy raw JSON stays in data/raw)", legacy_name)

    if report_info["record"] is not None:
        _report_public_copy(report_info)
        files_written.append(str(PUBLIC_REPORT_PDF.relative_to(ROOT)).replace("\\", "/"))
        files_written.append(str(Path(report_info["pdf_raw_path"]).relative_to(ROOT)).replace("\\", "/"))
    files_written.append(str(Path(spec.SUMMARY_REL).as_posix()))

    summary = build_summary(
        bundle,
        observations=observations,
        site_locations_by_date=site_locations_by_date,
        sat=sat,
        report_info=report_info,
        files_written=files_written,
    )
    write_json_atomic(SUMMARY_PATH, summary)
    return bundle, files_written, summary


def print_summary(
    bundle: dict,
    observations: list[dict],
    site_locations_by_date: dict[str, dict[str, dict]],
    files_written: list[str],
    pipeline: Pipeline,
    sat: dict,
) -> None:
    meta = bundle["meta"]
    print("")
    print("=" * 78)
    print("HEAT BRIEF PHX - RUN SUMMARY (schema v2.0)")
    print("=" * 78)
    print(
        f"Generated at        : {meta['generated_at']}   Primary Study Date: {meta['study_date']}   "
        f"Available: {', '.join(meta['available_dates'])}   Snapshot: {meta['snapshot_time_local']} local"
    )
    print(
        f"Credits spent       : {meta['credits_spent']} new (approved budget {spec.TOTAL_BUDGET_CREDITS}) + "
        f"{meta['prior_credits_spent']} prior = {meta['total_credits_spent']} total; paid POSTs this run: {pipeline.api_posts}"
    )
    print(f"AOI                 : {meta['aoi']['name']} ({meta['aoi']['id']}), ~{meta['aoi']['approximate_area_km2']} km²")
    for obs in observations:
        d = obs["tile_layer"]["diagnostics"]
        print(f"Study Date {obs['study_date']} ({spec.STUDY_DATE_LABELS[obs['study_date']]}):")
        print(f"  Tiles             : {d['n_tiles']} covering ~{d['tile_area_km2']} km²")
        print(f"  Snapshot temp     : {d['snapshot_temp_c']['min']} .. {d['snapshot_temp_c']['max']} C ({d['snapshot_temp_c']['distinct']} distinct); prop={d['snapshot']['temperature_property']}")
        print(f"  Exceedance hours  : {d['exceedance_hours']['min']} .. {d['exceedance_hours']['max']} h ({d['exceedance_hours']['distinct']} distinct); units={d['exceedance']['units']!r} prop={d['exceedance']['value_property']}")
        print(f"  Severity score    : {d['severity_score']['min']} .. {d['severity_score']['max']} ({d['severity_score']['distinct']} distinct); bands: {d['bands']}")
        print(f"  KMeans clusters   : {d['zone_diag']['distinct_clusters']} populated of 4; collapsed={d['collapsed']}")
        for z in obs["tile_layer"]["zones"]:
            print(
                f"    [{z['id']}] {z['label']:<19} tiles={z['tile_count']:<5} mean_score={z['mean_severity_score']} "
                f"mean_temp={z['mean_snapshot_temp_c']} mean_exc={z['mean_exceedance_hours']} range={z['min_severity_score']}..{z['max_severity_score']}"
            )
    print("Sites:")
    for s in bundle["sites"]:
        e = s["env"]
        print(f"  {s['id']} ({s['role']}): primary tile={s['tile_id']} score={s['severity_score']} ({s['severity_band']}) zone={s['zone_id']} '{s['zone_label']}' temp={s['snapshot_temp_c']} C exc={s['exceedance_hours']} h")
        for date in spec.STUDY_DATE_LABELS:
            loc = site_locations_by_date[date][s["id"]]
            bd = s["by_date"][date]
            extra = f" (~{loc['distance_m']} m)" if loc["method"] != "point_in_polygon" else ""
            print(f"      {date}: tile={bd['tile_id']} via {loc['method']}{extra} score={bd['severity_score']} ({bd['severity_band']}) zone={bd['zone_id']} temp={bd['snapshot_temp_c']} C exc={bd['exceedance_hours']} h")
        print(f"      env: anchor={e['anchor_temperature_c']} apparent={e['apparent_temperature_c']} wet_bulb={e['wet_bulb_temperature_c']} rh={e['relative_humidity_percent']} aqi={e['air_quality_idx']} ghi={e['solar_irradiance_ghi_w_m2']} elev={e['elevation_m']} tz={e['timezone']}")
        lc = s["land_cover"]
        if lc:
            print(f"      land_cover: {lc['image_url']} year={lc['image_year']} date={lc['image_date']} buckets={lc['buckets']}")
        else:
            print("      land_cover: null")
    hi = bundle["heat_intelligence"]
    if hi:
        print(f"Heat Intelligence   : anchor tile {hi['anchor_tile_id']} @ ({hi['anchor_coordinates']['lat']}, {hi['anchor_coordinates']['lon']}), {hi['anchor_snapshot_temp_f']} F, analyses={hi['analyses']}, pdf={hi['pdf_url']}")
    else:
        print("Heat Intelligence   : NOT INCLUDED (report call failed; see errors above)")
    if sat.get("failures"):
        print(f"Satellite failures  : {sat['failures']}")
    prov = meta["provenance"]
    print("Activity IDs / credits:")
    for e in prov["heatmaps"]:
        print(f"  {e['study_date']} snapshot  : {e['snapshot']['activity_id']}  ({e['snapshot']['credits']})")
        print(f"  {e['study_date']} exceedance: {e['exceedance']['activity_id']}  ({e['exceedance']['credits']})")
    for e in prov["env_params"]:
        print(f"  env_params {e['site_id']:<28}: {e['activity_id']}  ({e['credits']})")
    for e in prov["satellite"]:
        print(f"  satellite  {e['site_id']:<28}: {e['activity_id']}  ({e['credits']})")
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
    pipeline = Pipeline(
        RAW_DIR,
        client,
        offline=args.offline,
        poll_interval=args.poll_interval,
        max_new_credits=spec.TOTAL_BUDGET_CREDITS,
    )

    observations = step_heatmaps(pipeline, args)
    site_locations_by_date = compute_site_locations(observations)
    log_site_locations(observations, site_locations_by_date)

    primary = observations[-1]
    assert primary["study_date"] == spec.STUDY_DATE
    primary_tiles_by_id = {t["id"]: t for t in primary["tile_layer"]["tiles"]}

    env = step_env_params(pipeline, args, primary_tiles_by_id, site_locations_by_date[spec.STUDY_DATE])
    sat = step_satellites(pipeline, args)
    report_info = step_heat_intelligence(pipeline, args, primary["tile_layer"])

    bundle, files_written, _summary = export_all(
        observations=observations,
        site_locations_by_date=site_locations_by_date,
        env=env,
        sat=sat,
        report_info=report_info,
    )

    log.info("== Verify bundle ==")
    expect_report = report_info["record"] is not None
    issues = derive.validate_bundle(bundle, ROOT, expect_report=expect_report)
    if CANONICAL_BUNDLE.read_bytes() != PUBLIC_BUNDLE.read_bytes():
        issues.append("web/public copy differs from data/derived canonical bundle")
    if pipeline.committed_credits > spec.TOTAL_BUDGET_CREDITS:
        issues.append(f"committed credits {pipeline.committed_credits} exceed approved budget {spec.TOTAL_BUDGET_CREDITS}")
    if issues:
        for issue in issues:
            log.error("VALIDATION: %s", issue)
        print(f"VALIDATION FAILED with {len(issues)} issue(s); see log above.")
        return 4
    log.info(
        "bundle validation passed (%d observations, %d primary tiles, %d zones, %d sites, report=%s, satellites=%d/3)",
        len(bundle["observations"]),
        len(bundle["tiles"]),
        len(bundle["zones"]),
        len(bundle["sites"]),
        expect_report,
        len(bundle["meta"]["provenance"]["satellite"]),
    )
    print_summary(bundle, observations, site_locations_by_date, files_written, pipeline, sat)
    if sat.get("failures"):
        print("")
        print(f"NOTE: {len(sat['failures'])} satellite request(s) failed; affected Sites have land_cover=null (no extra calls made).")
    if report_info["error"]:
        print("")
        print("NOTE: Heat Intelligence report failed; bundle exported without it. Earlier calls are cached and will not be re-charged.")
        return 3
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Heat Brief PHX cache-first data pipeline (schema v2.0)")
    parser.add_argument("--api-key-file", default=None, help="Path to a file containing the FortyGuard API key (never logged)")
    parser.add_argument("--offline", action="store_true", help="Never call the API; fail on any cache miss")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="Seconds between status polls (default 5)")
    parser.add_argument("--heatmap-timeout", type=float, default=1800.0, help="Seconds to wait per heatmap task (default 1800)")
    parser.add_argument("--env-timeout", type=float, default=900.0, help="Seconds to wait per env_params task (default 900)")
    parser.add_argument("--satellite-timeout", type=float, default=1200.0, help="Seconds to wait per satellite task (default 1200)")
    parser.add_argument("--report-timeout", type=float, default=600.0, help="Seconds to wait for the Heat Intelligence report (default 600)")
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
