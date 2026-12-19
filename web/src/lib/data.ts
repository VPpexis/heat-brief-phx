import fs from 'node:fs';
import path from 'node:path';
import type { HeatBriefBundle } from './types';

const FILE_NAME = 'heat-brief-phx.json';

let cached: HeatBriefBundle | null = null;

interface Candidate {
  label: string;
  file: string;
}

/**
 * Reads the precomputed bundle at build time. There are no runtime data fetches:
 * the site is a static export and the bundle ships next to it under /data/.
 *
 * Lookup order:
 *  1. HEAT_BRIEF_DATA_PATH (development fixture outside the repo; never set in deploys)
 *  2. web/public/data/heat-brief-phx.json (the copy served to the browser)
 *  3. data/derived/heat-brief-phx.json (canonical committed copy written by the pipeline)
 */
export function loadBundle(): HeatBriefBundle {
  if (cached) return cached;

  const candidates: Candidate[] = [];
  const envPath = process.env.HEAT_BRIEF_DATA_PATH;
  if (envPath) candidates.push({ label: 'HEAT_BRIEF_DATA_PATH', file: path.resolve(envPath) });
  candidates.push({ label: 'web/public/data', file: path.join(process.cwd(), 'public', 'data', FILE_NAME) });
  candidates.push({ label: 'data/derived', file: path.join(process.cwd(), '..', 'data', 'derived', FILE_NAME) });

  const found = candidates.find((c) => fs.existsSync(c.file));
  if (!found) {
    throw new Error(
      `[heat-brief] Bundle not found. The pipeline must write ${FILE_NAME} before building. Looked in:\n` +
        candidates.map((c) => `  - ${c.file} (${c.label})`).join('\n') +
        `\nFor local UI work, point HEAT_BRIEF_DATA_PATH at a fixture outside the repo.`,
    );
  }
  if (found.label === 'data/derived') {
    console.warn(
      '[heat-brief] web/public/data/heat-brief-phx.json is missing; using data/derived. ' +
        'The JSON download link will 404 until the pipeline copies the bundle into web/public/data.',
    );
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(fs.readFileSync(found.file, 'utf8'));
  } catch (err) {
    throw new Error(`[heat-brief] ${found.file} is not valid JSON: ${(err as Error).message}`);
  }
  validateBundle(parsed, found.file);
  cached = parsed;
  return cached;
}

/* ------------------------------------------------------------------ */
/* Schema v2.0 validation                                              */
/* ------------------------------------------------------------------ */

function fail(file: string, message: string): never {
  throw new Error(`[heat-brief] Invalid bundle at ${file}: ${message}`);
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v);
}

function isNum(v: unknown): v is number {
  return typeof v === 'number' && Number.isFinite(v);
}

function isStr(v: unknown): v is string {
  return typeof v === 'string' && v.trim().length > 0;
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

function isIsoDate(v: unknown): v is string {
  return typeof v === 'string' && ISO_DATE.test(v);
}

function assertAscending(dates: string[], file: string, label: string) {
  for (let i = 1; i < dates.length; i++) {
    if (!(dates[i] > dates[i - 1])) {
      fail(file, `${label} must be in strictly ascending Study Date order (found ${dates[i - 1]} before ${dates[i]})`);
    }
  }
}

function isLatLon(v: unknown): v is { lat: number; lon: number } {
  return isObject(v) && isNum(v.lat) && isNum(v.lon);
}

function validateTiles(value: unknown, file: string, at: string): void {
  if (!Array.isArray(value) || value.length === 0) fail(file, `${at} must be a non-empty array`);
  const seen = new Set<string>();
  for (const [i, tile] of value.entries()) {
    if (!isObject(tile)) fail(file, `${at}[${i}] must be an object`);
    if (!isStr(tile.id)) fail(file, `${at}[${i}].id must be a non-empty string`);
    if (seen.has(tile.id)) fail(file, `${at}[${i}].id "${tile.id}" is duplicated`);
    seen.add(tile.id);
    if (!isLatLon(tile.centroid)) fail(file, `${at}[${i}].centroid must be {lat, lon}`);
    if (!isObject(tile.geometry) || tile.geometry.type !== 'Polygon' || !Array.isArray(tile.geometry.coordinates)) {
      fail(file, `${at}[${i}].geometry must be a Polygon`);
    }
    if (!Array.isArray((tile.geometry.coordinates as unknown[])[0])) {
      fail(file, `${at}[${i}].geometry.coordinates must hold a linear ring`);
    }
    for (const field of ['snapshot_temp_c', 'exceedance_hours', 'severity_score']) {
      if (!isNum(tile[field])) fail(file, `${at}[${i}].${field} must be a number`);
    }
    if (!isNum(tile.zone_id)) fail(file, `${at}[${i}].zone_id must be a number`);
    for (const field of ['severity_band', 'zone_label']) {
      if (!isStr(tile[field])) fail(file, `${at}[${i}].${field} must be a non-empty string`);
    }
  }
}

function validateZones(value: unknown, file: string, at: string): void {
  if (!Array.isArray(value) || value.length === 0) fail(file, `${at} must be a non-empty array`);
  const seen = new Set<number>();
  for (const [i, zone] of value.entries()) {
    if (!isObject(zone)) fail(file, `${at}[${i}] must be an object`);
    if (!isNum(zone.id)) fail(file, `${at}[${i}].id must be a number`);
    if (seen.has(zone.id)) fail(file, `${at}[${i}].id ${zone.id} is duplicated`);
    seen.add(zone.id);
    if (!isStr(zone.label)) fail(file, `${at}[${i}].label must be a non-empty string`);
    if (!isNum(zone.tile_count) || zone.tile_count < 0) fail(file, `${at}[${i}].tile_count must be a non-negative number`);
    for (const field of ['mean_severity_score', 'mean_snapshot_temp_c', 'mean_exceedance_hours', 'min_severity_score', 'max_severity_score']) {
      const v = zone[field];
      if (v !== null && !isNum(v)) fail(file, `${at}[${i}].${field} must be a number or null`);
    }
  }
}

function validateStep(value: unknown, file: string, at: string): void {
  if (!isObject(value)) fail(file, `${at} must be an object`);
  if (!isStr(value.activity_id)) fail(file, `${at}.activity_id must be a non-empty string`);
  if (!isNum(value.credits) || value.credits < 0) fail(file, `${at}.credits must be a non-negative number`);
  if (!isStr(value.fetched_at)) fail(file, `${at}.fetched_at must be a non-empty string`);
}

function validateSiteStep(value: unknown, file: string, at: string): void {
  validateStep(value, file, at);
  if (isObject(value) && !isStr(value.site_id)) fail(file, `${at}.site_id must be a non-empty string`);
}

function validateSiteReading(value: unknown, file: string, at: string): void {
  if (!isObject(value)) fail(file, `${at} must be an object`);
  if (!isStr(value.tile_id)) fail(file, `${at}.tile_id must be a non-empty string`);
  for (const field of ['snapshot_temp_c', 'exceedance_hours', 'severity_score']) {
    if (!isNum(value[field])) fail(file, `${at}.${field} must be a number`);
  }
  if (!isNum(value.zone_id)) fail(file, `${at}.zone_id must be a number`);
  for (const field of ['severity_band', 'zone_label']) {
    if (!isStr(value[field])) fail(file, `${at}.${field} must be a non-empty string`);
  }
}

const ENV_NUMBERS = [
  'anchor_temperature_c',
  'apparent_temperature_c',
  'wet_bulb_temperature_c',
  'relative_humidity_percent',
  'air_quality_idx',
  'solar_irradiance_ghi_w_m2',
  'elevation_m',
] as const;

const BUCKET_KEYS = ['impervious_pct', 'vegetation_pct', 'bare_pct', 'water_pct', 'other_pct'] as const;

function validateLandCover(value: unknown, file: string, at: string): void {
  if (value === null) return;
  if (!isObject(value)) fail(file, `${at} must be an object or null`);
  if (value.image_url !== undefined && value.image_url !== null && typeof value.image_url !== 'string') {
    fail(file, `${at}.image_url must be a string or null`);
  }
  const year = value.image_year;
  if (year !== undefined && year !== null && typeof year !== 'string' && !isNum(year)) {
    fail(file, `${at}.image_year must be a string, number or null`);
  }
  if (value.image_date !== undefined && value.image_date !== null && typeof value.image_date !== 'string') {
    fail(file, `${at}.image_date must be a string or null`);
  }
  if (value.segments !== undefined && value.segments !== null) {
    if (!isObject(value.segments)) fail(file, `${at}.segments must be an object or null`);
    for (const [name, v] of Object.entries(value.segments)) {
      if (!isNum(v)) fail(file, `${at}.segments["${name}"] must be a number`);
    }
  }
  if (!isObject(value.buckets)) fail(file, `${at}.buckets must be an object`);
  for (const key of BUCKET_KEYS) {
    if (!isNum(value.buckets[key])) fail(file, `${at}.buckets.${key} must be a number`);
  }
}

function validateBundle(data: unknown, file: string): asserts data is HeatBriefBundle {
  if (!isObject(data)) fail(file, 'top level must be an object');
  if (!('meta' in data)) fail(file, 'missing key "meta"');
  const meta = data.meta;
  if (!isObject(meta)) fail(file, 'meta must be an object');
  if (typeof meta.schema_version !== 'string' || !/^2(\.|$)/.test(meta.schema_version)) {
    fail(
      file,
      `meta.schema_version must be 2.x (found ${JSON.stringify(meta.schema_version)}). This UI implements schema v2.0; rebuild the bundle with the v2 pipeline.`,
    );
  }
  for (const key of ['meta', 'observations', 'tiles', 'zones', 'sites', 'reference_points', 'heat_intelligence', 'methodology']) {
    if (!(key in data)) fail(file, `missing key "${key}"`);
  }

  /* ---------------- meta ---------------- */
  for (const key of [
    'product',
    'schema_version',
    'generated_at',
    'methodology_version',
    'study_date',
    'available_dates',
    'timezone',
    'timezone_label',
    'snapshot_time_local',
    'exceedance_threshold_c',
    'exceedance_direction',
    'credits_spent',
    'aoi',
    'links',
    'provenance',
    'citations',
    'limitations',
  ]) {
    if (!(key in meta)) fail(file, `meta.${key} is missing`);
  }
  if (!isIsoDate(meta.study_date)) fail(file, 'meta.study_date must be a YYYY-MM-DD date');
  if (!isNum(meta.exceedance_threshold_c)) fail(file, 'meta.exceedance_threshold_c must be a number');
  if (!isNum(meta.credits_spent)) fail(file, 'meta.credits_spent must be a number');
  for (const key of ['prior_credits_spent', 'total_credits_spent'] as const) {
    if (meta[key] !== undefined && !isNum(meta[key])) fail(file, `meta.${key} must be a number when present`);
  }
  if (!Array.isArray(meta.available_dates) || meta.available_dates.length === 0 || !meta.available_dates.every(isIsoDate)) {
    fail(file, 'meta.available_dates must be a non-empty array of YYYY-MM-DD dates');
  }
  const availableDates = meta.available_dates as string[];
  assertAscending(availableDates, file, 'meta.available_dates');

  if (!Array.isArray(meta.citations)) fail(file, 'meta.citations must be an array');
  for (const [i, c] of meta.citations.entries()) {
    if (!isObject(c) || !isStr(c.id) || !isStr(c.label) || !isStr(c.url)) {
      fail(file, `meta.citations[${i}] must be {id, label, url}`);
    }
  }
  if (!Array.isArray(meta.limitations) || !meta.limitations.every((l) => typeof l === 'string')) {
    fail(file, 'meta.limitations must be an array of strings');
  }

  const aoi = meta.aoi;
  if (!isObject(aoi)) fail(file, 'meta.aoi must be an object');
  for (const field of ['id', 'name', 'place', 'description']) {
    if (isObject(aoi) && !isStr(aoi[field])) fail(file, `meta.aoi.${field} must be a non-empty string`);
  }
  if (!isObject(aoi) || !isObject(aoi.bounds) || !isObject(aoi.polygon)) fail(file, 'meta.aoi.bounds and meta.aoi.polygon are required');
  const bounds = aoi.bounds as Record<string, unknown>;
  for (const side of ['west', 'east', 'south', 'north']) {
    if (!isNum(bounds[side])) fail(file, `meta.aoi.bounds.${side} must be a number`);
  }
  if (!isNum(aoi.approximate_area_km2)) fail(file, 'meta.aoi.approximate_area_km2 must be a number');
  if (!isLatLon(aoi.center)) fail(file, 'meta.aoi.center must be {lat, lon}');
  const polygon = aoi.polygon as Record<string, unknown>;
  if (polygon.type !== 'Polygon' || !Array.isArray(polygon.coordinates)) fail(file, 'meta.aoi.polygon must be a Polygon');

  const links = meta.links;
  if (!isObject(links) || !isStr(links.json_brief) || !isStr(links.pdf_brief) || !isStr(links.heat_intelligence_report)) {
    fail(file, 'meta.links must carry json_brief, pdf_brief and heat_intelligence_report');
  }

  /* ---------------- observations ---------------- */
  if (!Array.isArray(data.observations) || data.observations.length === 0) {
    fail(file, 'observations must be a non-empty array');
  }
  const obsDates: string[] = [];
  for (const [i, obs] of data.observations.entries()) {
    if (!isObject(obs)) fail(file, `observations[${i}] must be an object`);
    if (!isIsoDate(obs.study_date)) fail(file, `observations[${i}].study_date must be YYYY-MM-DD`);
    if (!isStr(obs.label)) fail(file, `observations[${i}].label must be a non-empty string`);
    validateTiles(obs.tiles, file, `observations[${i}].tiles`);
    validateZones(obs.zones, file, `observations[${i}].zones`);
    obsDates.push(obs.study_date as string);
  }
  assertAscending(obsDates, file, 'observations');
  if (obsDates.join('|') !== availableDates.join('|')) {
    fail(
      file,
      `observations Study Dates (${obsDates.join(', ')}) must match meta.available_dates (${availableDates.join(', ')}) in ascending order`,
    );
  }
  if (meta.study_date !== obsDates[obsDates.length - 1]) {
    fail(file, `meta.study_date (${String(meta.study_date)}) must be the latest Study Date (${obsDates[obsDates.length - 1]})`);
  }

  validateTiles(data.tiles, file, 'tiles');
  validateZones(data.zones, file, 'zones');

  // The top-level tiles / zones are documented mirrors of the primary (latest) observation.
  const lastObs = data.observations[data.observations.length - 1];
  if (isObject(lastObs) && Array.isArray(lastObs.tiles) && Array.isArray(data.tiles) && lastObs.tiles.length !== data.tiles.length) {
    fail(
      file,
      `top-level tiles must mirror the primary observation (${lastObs.tiles.length} tiles in observations vs ${data.tiles.length} at top level)`,
    );
  }
  if (isObject(lastObs) && Array.isArray(lastObs.zones) && Array.isArray(data.zones) && lastObs.zones.length !== data.zones.length) {
    fail(
      file,
      `top-level zones must mirror the primary observation (${lastObs.zones.length} zones in observations vs ${data.zones.length} at top level)`,
    );
  }

  /* ---------------- sites ---------------- */
  if (!Array.isArray(data.sites) || data.sites.length === 0) fail(file, 'sites must be a non-empty array');
  const siteIds = new Set<string>();
  for (const [i, site] of data.sites.entries()) {
    if (!isObject(site)) fail(file, `sites[${i}] must be an object`);
    for (const field of ['id', 'name', 'role', 'role_label', 'address', 'tile_id']) {
      if (!isStr(site[field])) fail(file, `sites[${i}].${field} must be a non-empty string`);
    }
    if (siteIds.has(site.id as string)) fail(file, `sites[${i}].id "${String(site.id)}" is duplicated`);
    siteIds.add(site.id as string);
    if (!isLatLon(site.coordinates)) fail(file, `sites[${i}].coordinates must be {lat, lon}`);
    for (const field of ['snapshot_temp_c', 'exceedance_hours', 'severity_score', 'zone_id']) {
      if (!isNum(site[field])) fail(file, `sites[${i}].${field} must be a number`);
    }
    for (const field of ['severity_band', 'zone_label']) {
      if (!isStr(site[field])) fail(file, `sites[${i}].${field} must be a non-empty string`);
    }
    if (!isObject(site.env)) fail(file, `sites[${i}].env is required`);
    for (const field of ENV_NUMBERS) {
      if (isObject(site.env) && !isNum(site.env[field])) fail(file, `sites[${i}].env.${field} must be a number`);
    }
    validateLandCover(site.land_cover, file, `sites[${i}].land_cover`);
    if (!isObject(site.by_date)) fail(file, `sites[${i}].by_date must be an object keyed by Study Date`);
    for (const date of obsDates) {
      if (!(date in site.by_date)) fail(file, `sites[${i}].by_date is missing the ${date} reading`);
      validateSiteReading(site.by_date[date], file, `sites[${i}].by_date["${date}"]`);
    }
    for (const key of Object.keys(site.by_date)) {
      if (!obsDates.includes(key)) fail(file, `sites[${i}].by_date has unknown Study Date "${key}"`);
    }
  }

  /* ---------------- reference points ---------------- */
  if (!Array.isArray(data.reference_points)) fail(file, 'reference_points must be an array');
  for (const [i, rp] of data.reference_points.entries()) {
    if (!isObject(rp) || !isStr(rp.id) || !isStr(rp.name) || !isStr(rp.note) || !isLatLon(rp.coordinates)) {
      fail(file, `reference_points[${i}] must be {id, name, note, coordinates}`);
    }
  }

  /* ---------------- heat intelligence ---------------- */
  const hi = data.heat_intelligence;
  if (!isObject(hi)) fail(file, 'heat_intelligence must be an object');
  for (const field of ['title', 'anchor_tile_id', 'pdf_url']) {
    if (isObject(hi) && !isStr(hi[field])) fail(file, `heat_intelligence.${field} must be a non-empty string`);
  }
  if (!isObject(hi) || !isLatLon(hi.anchor_coordinates)) fail(file, 'heat_intelligence.anchor_coordinates must be {lat, lon}');
  if (!isNum(hi.anchor_snapshot_temp_f)) fail(file, 'heat_intelligence.anchor_snapshot_temp_f must be a number');
  if (!Array.isArray(hi.analyses) || !hi.analyses.every((a) => typeof a === 'string')) fail(file, 'heat_intelligence.analyses must be an array of strings');
  if (hi.summary !== undefined && hi.summary !== null && typeof hi.summary !== 'string') fail(file, 'heat_intelligence.summary must be a string or null');

  /* ---------------- methodology ---------------- */
  const methodology = data.methodology;
  if (!isObject(methodology)) fail(file, 'methodology must be an object');
  for (const field of ['score', 'zones', 'units']) {
    if (isObject(methodology) && typeof methodology[field] !== 'string') fail(file, `methodology.${field} must be a string`);
  }
  if (!isObject(methodology) || !Array.isArray(methodology.bands) || methodology.bands.length === 0) fail(file, 'methodology.bands must be a non-empty array');
  for (const [i, band] of (methodology.bands as unknown[]).entries()) {
    if (!isObject(band) || !isStr(band.label) || !isNum(band.min) || !isNum(band.max)) {
      fail(file, `methodology.bands[${i}] must be {label, min, max}`);
    }
  }
  if (!Array.isArray(methodology.data_caveats) || !methodology.data_caveats.every((c) => typeof c === 'string')) {
    fail(file, 'methodology.data_caveats must be an array of strings');
  }

  /* ---------------- provenance ---------------- */
  const prov = meta.provenance;
  if (!isObject(prov)) fail(file, 'meta.provenance must be an object');
  if (!isObject(prov) || !Array.isArray(prov.heatmaps)) fail(file, 'meta.provenance.heatmaps must be an array');
  const heatmaps = (isObject(prov) ? prov.heatmaps : []) as unknown[];
  if (heatmaps.length !== obsDates.length) {
    fail(file, `meta.provenance.heatmaps must have one entry per Study Date (${obsDates.length}); found ${heatmaps.length}`);
  }
  let creditsSum = 0;
  const countStep = (step: unknown, at: string): number => {
    validateStep(step, file, at);
    return isObject(step) && isNum(step.credits) ? step.credits : 0;
  };
  for (const [i, entry] of heatmaps.entries()) {
    if (!isObject(entry)) fail(file, `meta.provenance.heatmaps[${i}] must be an object`);
    if (isObject(entry) && entry.study_date !== obsDates[i]) {
      fail(file, `meta.provenance.heatmaps[${i}].study_date must be ${obsDates[i]} (ascending)`);
    }
    creditsSum += countStep(isObject(entry) ? entry.snapshot : null, `meta.provenance.heatmaps[${i}].snapshot`);
    creditsSum += countStep(isObject(entry) ? entry.exceedance : null, `meta.provenance.heatmaps[${i}].exceedance`);
  }
  for (const key of ['env_params', 'satellite'] as const) {
    if (!Array.isArray(prov[key])) fail(file, `meta.provenance.${key} must be an array`);
    for (const [i, step] of ((prov[key] as unknown[]) ?? []).entries()) {
      validateSiteStep(step, file, `meta.provenance.${key}[${i}]`);
      if (isObject(step) && isNum(step.credits)) creditsSum += step.credits;
    }
  }
  creditsSum += countStep(prov.heat_intelligence, 'meta.provenance.heat_intelligence');
  if (creditsSum !== meta.credits_spent) {
    console.warn(
      `[heat-brief] Provenance credits add up to ${creditsSum} but meta.credits_spent is ${String(meta.credits_spent)}. ` +
        'Check for a failed request or an incomplete provenance ledger.',
    );
  }
  if (isNum(meta.prior_credits_spent) && isNum(meta.total_credits_spent) && meta.total_credits_spent !== meta.credits_spent + meta.prior_credits_spent) {
    console.warn(
      `[heat-brief] meta.total_credits_spent (${meta.total_credits_spent}) differs from credits_spent + prior_credits_spent (${meta.credits_spent + meta.prior_credits_spent}).`,
    );
  }
}
