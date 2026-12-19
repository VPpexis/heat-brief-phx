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

function fail(file: string, message: string): never {
  throw new Error(`[heat-brief] Invalid bundle at ${file}: ${message}`);
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v);
}

function isNum(v: unknown): v is number {
  return typeof v === 'number' && Number.isFinite(v);
}

function validateBundle(data: unknown, file: string): asserts data is HeatBriefBundle {
  if (!isObject(data)) fail(file, 'top level must be an object');
  for (const key of ['meta', 'tiles', 'zones', 'sites', 'reference_points', 'heat_intelligence', 'context', 'methodology']) {
    if (!(key in data)) fail(file, `missing key "${key}"`);
  }
  const meta = data.meta;
  if (!isObject(meta)) fail(file, 'meta must be an object');
  for (const key of ['study_date', 'snapshot_time_local', 'timezone_label', 'timezone', 'exceedance_threshold_c', 'credits_spent', 'aoi', 'links', 'provenance', 'citations', 'limitations']) {
    if (!(key in meta)) fail(file, `meta.${key} is missing`);
  }
  if (!Array.isArray(data.tiles) || data.tiles.length === 0) fail(file, 'tiles must be a non-empty array');
  if (!Array.isArray(data.sites) || data.sites.length === 0) fail(file, 'sites must be a non-empty array');
  if (!Array.isArray(data.zones) || data.zones.length === 0) fail(file, 'zones must be a non-empty array');
  if (!Array.isArray(data.reference_points)) fail(file, 'reference_points must be an array');
  if (!Array.isArray(meta.citations)) fail(file, 'meta.citations must be an array');

  const aoi = meta.aoi;
  if (!isObject(aoi) || !isObject(aoi.bounds) || !isObject(aoi.polygon)) fail(file, 'meta.aoi.bounds and meta.aoi.polygon are required');
  const bounds = aoi.bounds as Record<string, unknown>;
  for (const side of ['west', 'east', 'south', 'north']) {
    if (!isNum(bounds[side])) fail(file, `meta.aoi.bounds.${side} must be a number`);
  }
  if (!Array.isArray(data.tiles)) return;
  for (const [i, tile] of (data.tiles as unknown[]).entries()) {
    if (!isObject(tile)) fail(file, `tiles[${i}] must be an object`);
    if (typeof tile.id !== 'string') fail(file, `tiles[${i}].id must be a string`);
    if (!isObject(tile.centroid) || !isNum(tile.centroid.lat) || !isNum(tile.centroid.lon)) fail(file, `tiles[${i}].centroid is invalid`);
    if (!isObject(tile.geometry) || tile.geometry.type !== 'Polygon' || !Array.isArray(tile.geometry.coordinates)) {
      fail(file, `tiles[${i}].geometry must be a Polygon`);
    }
    for (const field of ['snapshot_temp_c', 'exceedance_hours', 'severity_score']) {
      if (!isNum(tile[field])) fail(file, `tiles[${i}].${field} must be a number`);
    }
    for (const field of ['severity_band', 'zone_label']) {
      if (typeof tile[field] !== 'string') fail(file, `tiles[${i}].${field} must be a string`);
    }
  }
  for (const [i, site] of (data.sites as unknown[]).entries()) {
    if (!isObject(site)) fail(file, `sites[${i}] must be an object`);
    if (typeof site.id !== 'string' || typeof site.name !== 'string' || typeof site.role !== 'string') fail(file, `sites[${i}] is missing id/name/role`);
    if (!isObject(site.coordinates) || !isNum(site.coordinates.lat) || !isNum(site.coordinates.lon)) fail(file, `sites[${i}].coordinates is invalid`);
    if (!isObject(site.env)) fail(file, `sites[${i}].env is required`);
    if (site.land_cover !== null && !isObject(site.land_cover)) fail(file, `sites[${i}].land_cover must be an object or null`);
  }
  for (const [i, zone] of (data.zones as unknown[]).entries()) {
    if (!isObject(zone) || typeof zone.label !== 'string' || !isNum(zone.tile_count)) fail(file, `zones[${i}] is invalid`);
    for (const field of ['mean_severity_score', 'mean_snapshot_temp_c', 'mean_exceedance_hours', 'min_severity_score', 'max_severity_score']) {
      const v = zone[field];
      if (v !== null && !isNum(v)) fail(file, `zones[${i}].${field} must be a number or null`);
    }
  }
  const hi = data.heat_intelligence;
  if (!isObject(hi) || typeof hi.title !== 'string' || !isObject(hi.anchor_coordinates)) fail(file, 'heat_intelligence is invalid');
  const ctx = data.context;
  if (!isObject(ctx) || !Array.isArray(ctx.why_this_aoi)) fail(file, 'context.why_this_aoi must be an array');
  const method = data.methodology;
  if (!isObject(method) || !Array.isArray(method.bands) || !Array.isArray(method.data_caveats)) fail(file, 'methodology is invalid');
}
