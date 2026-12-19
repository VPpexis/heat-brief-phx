import type { Aoi, HeatBriefBundle, Observation, Site, SiteDateReading, Tile, Zone } from './types';
import { computeDomains, isZonePopulated, type TileDomains } from './scales';
import { fmtInt, hours, km2, num, percent, plural, score, shortSiteName, temp } from './format';

/* ------------------------------------------------------------------ */
/* Heat field summary                                                  */
/* ------------------------------------------------------------------ */

export interface FieldSummary {
  tileCount: number;
  domains: TileDomains;
  scoreMin: number;
  scoreMax: number;
  /** True when Snapshot temperature and Exceedance are identical on every tile. */
  uniformField: boolean;
  bandsPresent: string[];
  populatedZones: Zone[];
  emptyZones: Zone[];
  singleZone: boolean;
}

/** Everything below is computed from one Study Date's tiles and zones. */
export function summarizeField(tiles: Tile[], zones: Zone[]): FieldSummary {
  const domains = computeDomains(tiles);
  let scoreMin = Infinity;
  let scoreMax = -Infinity;
  const bands = new Set<string>();
  for (const t of tiles) {
    if (t.severity_score < scoreMin) scoreMin = t.severity_score;
    if (t.severity_score > scoreMax) scoreMax = t.severity_score;
    if (t.severity_band) bands.add(t.severity_band);
  }
  if (!Number.isFinite(scoreMin)) scoreMin = 0;
  if (!Number.isFinite(scoreMax)) scoreMax = 0;
  const sortedZones = [...zones].sort((a, b) => a.id - b.id);
  const populatedZones = sortedZones.filter(isZonePopulated);
  const emptyZones = sortedZones.filter((z) => !isZonePopulated(z));
  return {
    tileCount: tiles.length,
    domains,
    scoreMin,
    scoreMax,
    uniformField: domains.tempUniform && domains.exceedUniform,
    bandsPresent: [...bands],
    populatedZones,
    emptyZones,
    singleZone: populatedZones.length === 1 && emptyZones.length > 0,
  };
}

/** The observation for the primary (latest) Study Date. */
export function primaryObservation(bundle: HeatBriefBundle): Observation {
  return bundle.observations.find((o) => o.study_date === bundle.meta.study_date) ?? bundle.observations[bundle.observations.length - 1];
}

/* ------------------------------------------------------------------ */
/* Geometry helpers (planar approximations, good to ~1%)               */
/* ------------------------------------------------------------------ */

const METERS_PER_DEG_LAT = 111_320;

function metersPerDegLon(lat: number): number {
  return METERS_PER_DEG_LAT * Math.cos((lat * Math.PI) / 180);
}

export function haversineMeters(aLat: number, aLon: number, bLat: number, bLon: number): number {
  const R = 6_371_008.8;
  const rad = (d: number) => (d * Math.PI) / 180;
  const dLat = rad(bLat - aLat);
  const dLon = rad(bLon - aLon);
  const s = Math.sin(dLat / 2) ** 2 + Math.cos(rad(aLat)) * Math.cos(rad(bLat)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(s)));
}

/** Ray-casting point-in-ring test; ring is [[lon, lat], ...]. */
export function ringContainsPoint(ring: number[][], lon: number, lat: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0];
    const yi = ring[i][1];
    const xj = ring[j][0];
    const yj = ring[j][1];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function ringAreaKm2(ring: number[][], refLat: number): number {
  const mLon = metersPerDegLon(refLat);
  let sum = 0;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0] * mLon;
    const yi = ring[i][1] * METERS_PER_DEG_LAT;
    const xj = ring[j][0] * mLon;
    const yj = ring[j][1] * METERS_PER_DEG_LAT;
    sum += xj * yi - xi * yj;
  }
  return Math.abs(sum / 2) / 1_000_000;
}

/** Approximate area covered by the returned tile polygons. */
export function tileCoverageKm2(tiles: Tile[], refLat: number): number {
  let total = 0;
  for (const t of tiles) {
    const outer = t.geometry?.coordinates?.[0];
    if (outer && outer.length >= 4) total += ringAreaKm2(outer, refLat);
  }
  return total;
}

/* ------------------------------------------------------------------ */
/* Site coverage                                                       */
/* ------------------------------------------------------------------ */

export interface SiteCoverage {
  /** True when the Site point falls inside at least one returned tile. */
  inside: boolean;
  assignedTileId: string | null;
  /** Distance from the Site to the centroid of its assigned tile. */
  distanceM: number;
}

function readingFor(site: Site, studyDate?: string): SiteDateReading | null {
  if (studyDate && site.by_date && site.by_date[studyDate]) return site.by_date[studyDate];
  return null;
}

/**
 * Where a Site sits relative to one Study Date's returned tiles. The assigned
 * tile comes from the Site's reading for that date (the nearest-centroid
 * fallback is already recorded there by the pipeline); without a Study Date
 * the Site's primary tile_id is used.
 */
export function siteCoverage(site: Site, tiles: Tile[], studyDate?: string): SiteCoverage {
  const lon = site.coordinates.lon;
  const lat = site.coordinates.lat;
  const inside = tiles.some((t) => {
    const outer = t.geometry?.coordinates?.[0];
    return Array.isArray(outer) && ringContainsPoint(outer, lon, lat);
  });
  const assignedId = readingFor(site, studyDate)?.tile_id ?? site.tile_id;
  const assigned = tiles.find((t) => t.id === assignedId) ?? null;
  const distanceM = assigned ? haversineMeters(lat, lon, assigned.centroid.lat, assigned.centroid.lon) : 0;
  return { inside, assignedTileId: assigned ? assigned.id : null, distanceM };
}

/* ------------------------------------------------------------------ */
/* Data-driven notes (uniform field, coverage, Zone collapse)          */
/* ------------------------------------------------------------------ */

export interface FieldNote {
  id: 'uniform' | 'zones' | 'coverage' | 'outside-sites';
  title: string;
  body: string;
}

export interface FieldNoteInput {
  aoi: Aoi;
  sites: Site[];
  /** The tiles of the Study Date the notes describe. */
  tiles: Tile[];
  zones: Zone[];
  /** Study Date those tiles belong to; selects each Site's assigned tile. */
  studyDate?: string;
}

/**
 * Calm, factual notes about the limits of what one Study Date's observations
 * actually returned. Everything is computed from the bundle so the wording
 * stays true when the tiles, zones or Sites change.
 */
export function fieldNotes({ aoi, sites, tiles, zones, studyDate }: FieldNoteInput): FieldNote[] {
  const field = summarizeField(tiles, zones);
  const notes: FieldNote[] = [];
  const { tempMin, exceedMin } = field.domains;
  const uniqueScore = field.scoreMin === field.scoreMax;
  const uniqueBand = field.bandsPresent.length === 1 ? field.bandsPresent[0] : null;

  if (field.uniformField) {
    notes.push({
      id: 'uniform',
      title: 'One heat class covers the AOI',
      body:
        `All ${plural(field.tileCount, 'tile')} returned the same heat reading: Snapshot ${temp(tempMin, 2).pair} and Exceedance ${hours(exceedMin, 1)}. ` +
        (uniqueScore && uniqueBand
          ? `With no tile-to-tile difference, every tile has a Heat Severity Score of ${score(field.scoreMin)} (${uniqueBand} band)`
          : 'With no tile-to-tile difference, the Heat Severity Score does not separate tiles') +
        (field.populatedZones.length > 0
          ? ` and every tile falls in one Heat Zone, ${field.populatedZones[0].label}. `
          : '. ') +
        'Tile-to-tile heat differences are not resolved for this AOI and Study Date.',
    });
  }

  if (field.singleZone || field.emptyZones.length > 0) {
    const emptyLabels = field.emptyZones.map((z) => z.label).join(', ');
    const populated = field.populatedZones.map((z) => `${z.label} (${plural(z.tile_count, 'tile')})`).join(', ') || 'none';
    notes.push({
      id: 'zones',
      title: `Heat Zones: ${field.populatedZones.length} of ${zones.length} populated`,
      body: `${field.singleZone ? 'Because every tile carries the same heat values, KMeans ' : 'The clustering '}placed tiles in ${populated}. ${emptyLabels ? `${emptyLabels} ${field.emptyZones.length === 1 ? 'has' : 'have'} no tiles, so ${field.emptyZones.length === 1 ? 'its' : 'their'} summary values are empty.` : ''}`.trim(),
    });
  }

  const refLat = aoi.center?.lat ?? (aoi.bounds.south + aoi.bounds.north) / 2;
  const coverage = tileCoverageKm2(tiles, refLat);
  const aoiArea = aoi.approximate_area_km2 || 0;
  if (aoiArea > 0 && coverage < aoiArea * 0.97) {
    const share = Math.round((coverage / aoiArea) * 100);
    notes.push({
      id: 'coverage',
      title: 'Tiles cover part of the AOI',
      body: `The returned tiles cover about ${share}% of the ${km2(aoiArea)} AOI (roughly ${num(coverage, 2)} km²). The rest of the AOI has no tile readings, so the uncovered area shows only the basemap and the AOI outline.`,
    });
  }

  const outside = sites
    .map((s) => ({ site: s, cov: siteCoverage(s, tiles, studyDate) }))
    .filter((x) => !x.cov.inside);
  if (outside.length > 0) {
    const clauses = outside.map(
      ({ cov }) =>
        `its heat readings come from the nearest tile centroid${cov.assignedTileId ? ` (tile ${cov.assignedTileId})` : ''}, about ${fmtInt(cov.distanceM)} m away`,
    );
    notes.push({
      id: 'outside-sites',
      title: outside.length === 1 ? `${shortSiteName(outside[0].site.name)} sits outside tile coverage` : `${outside.length} Sites sit outside tile coverage`,
      body: outside
        .map(({ site }, i) => `${site.name}${outside.length > 1 ? ` (${site.role_label})` : ''} is not inside any returned tile, so ${clauses[i]}.`)
        .join(' '),
    });
  }

  return notes;
}

/** "131 tiles", "2 Sites" style count for legends and notes. */
export function countLabel(count: number, one: string, many?: string): string {
  return plural(count, one, many);
}

/* ------------------------------------------------------------------ */
/* Study Date summaries (multi-year views)                             */
/* ------------------------------------------------------------------ */

export interface ObservationSummary {
  studyDate: string;
  label: string;
  tileCount: number;
  scoreMin: number;
  scoreMax: number;
  /** Bands present on this date, in methodology band order. */
  bands: string[];
  tempMin: number;
  tempMax: number;
  tempUniform: boolean;
  exceedMin: number;
  exceedMax: number;
  exceedUniform: boolean;
  uniformField: boolean;
  zoneCount: number;
  populatedZones: number;
  emptyZones: number;
}

export function summarizeObservation(obs: Observation, bandLabels: string[]): ObservationSummary {
  const field = summarizeField(obs.tiles, obs.zones);
  const present = new Set(field.bandsPresent);
  const bands = bandLabels.filter((label) => present.has(label));
  for (const label of field.bandsPresent) if (!bands.includes(label)) bands.push(label);
  return {
    studyDate: obs.study_date,
    label: obs.label,
    tileCount: field.tileCount,
    scoreMin: field.scoreMin,
    scoreMax: field.scoreMax,
    bands,
    tempMin: field.domains.tempMin,
    tempMax: field.domains.tempMax,
    tempUniform: field.domains.tempUniform,
    exceedMin: field.domains.exceedMin,
    exceedMax: field.domains.exceedMax,
    exceedUniform: field.domains.exceedUniform,
    uniformField: field.uniformField,
    zoneCount: obs.zones.length,
    populatedZones: field.populatedZones.length,
    emptyZones: field.emptyZones.length,
  };
}

/* ------------------------------------------------------------------ */
/* Key findings for the printable brief (primary Study Date)           */
/* ------------------------------------------------------------------ */

export interface Finding {
  id: string;
  lead: string;
  text: string;
}

function listClauses(parts: string[]): string {
  if (parts.length <= 1) return parts.join('');
  if (parts.length === 2) return `${parts[0]} and ${parts[1]}`;
  return `${parts.slice(0, -1).join(', ')}, and ${parts[parts.length - 1]}`;
}

/**
 * Short, factual findings computed from the primary Study Date of the bundle
 * for the printable brief. Every number comes from the data.
 */
export function briefFindings(bundle: HeatBriefBundle): Finding[] {
  const { meta, tiles, zones, sites } = bundle;
  const studyDate = meta.study_date;
  const field = summarizeField(tiles, zones);
  const notes = fieldNotes({ aoi: meta.aoi, sites, tiles, zones, studyDate });
  const out: Finding[] = [];
  const { tempMin, exceedMin } = field.domains;

  if (field.uniformField) {
    const band = field.bandsPresent.length === 1 ? field.bandsPresent[0] : null;
    const zone = field.populatedZones.length === 1 ? field.populatedZones[0].label : null;
    out.push({
      id: 'heat',
      lead: 'One heat reading covers the AOI.',
      text:
        `On ${studyDate}, all ${plural(field.tileCount, 'tile')} returned Snapshot ${temp(tempMin, 2).pair} and Exceedance ${hours(exceedMin, 1)}. ` +
        `Every tile scores ${score(field.scoreMin)}${band ? ` (${band})` : ''}${zone ? ` and falls in ${zone}` : ''}; ` +
        'tile-to-tile heat differences are not resolved for this AOI and Study Date.',
    });
  } else if (field.populatedZones.length > 0) {
    const sorted = [...field.populatedZones].sort(
      (a, b) => (b.mean_severity_score as number) - (a.mean_severity_score as number),
    );
    const top = sorted[0];
    const low = sorted[sorted.length - 1];
    out.push({
      id: 'heat',
      lead: 'Heat varies across the AOI.',
      text: `On ${studyDate}, Heat Severity Score ranges from ${score(field.scoreMin)} to ${score(field.scoreMax)}. ${top.label} has the highest mean (${score(
        top.mean_severity_score as number,
      )}); ${low.label} has the lowest (${score(low.mean_severity_score as number)}).`,
    });
  } else if (field.emptyZones.length > 0) {
    out.push({
      id: 'heat',
      lead: 'Heat Zones are not populated.',
      text: `${field.emptyZones.length} of ${zones.length} Heat Zones have no tiles on this Study Date, so no zone summaries are reported.`,
    });
  }

  if (sites.length > 0) {
    const readings = sites.map((s) => ({ site: s, at: s.env?.apparent_temperature_c }));
    const numeric = readings.filter((r): r is { site: Site; at: number } => typeof r.at === 'number' && Number.isFinite(r.at));
    const sameTile = new Set(sites.map((s) => `${s.snapshot_temp_c}|${s.exceedance_hours}`)).size === 1;
    if (numeric.length > 0) {
      const max = Math.max(...numeric.map((r) => r.at));
      const min = Math.min(...numeric.map((r) => r.at));
      const names = (v: number) =>
        numeric
          .filter((r) => r.at === v)
          .map((r) => shortSiteName(r.site.name))
          .join(' and ');
      const range =
        max === min
          ? `Apparent temperature is ${temp(max, 1).pair} at ${numeric.length === sites.length ? 'all ' : ''}${plural(numeric.length, 'Site')}`
          : `Apparent temperature ranges from ${temp(min, 1).pair} at ${names(min)} to ${temp(max, 1).pair} at ${names(max)}`;
      out.push({
        id: 'sites',
        lead: 'Comfort reading at the Sites.',
        text: `${range}${
          sameTile
            ? `, and every Site inherits the same tile reading (Snapshot ${temp(sites[0].snapshot_temp_c, 1).pair}, Exceedance ${hours(
                sites[0].exceedance_hours,
                1,
              )})`
            : ''
        }.`,
      });
    }
  }

  const coverage = notes.find((n) => n.id === 'coverage');
  const outside = notes.find((n) => n.id === 'outside-sites');
  const zonesNote = notes.find((n) => n.id === 'zones');
  if (coverage || outside) {
    out.push({
      id: 'coverage',
      lead: 'Tile coverage stops short of the whole AOI.',
      text: [coverage?.body, outside?.body].filter(Boolean).join(' '),
    });
  }
  if (zonesNote && !field.singleZone) {
    out.push({ id: 'zones', lead: 'Some Heat Zones are empty.', text: zonesNote.body });
  }

  const measured = sites.filter((s) => s.land_cover);
  const unmeasured = sites.filter((s) => !s.land_cover);
  if (measured.length >= 2) {
    const pct = (s: Site, key: 'impervious_pct' | 'vegetation_pct') => percent(Number(s.land_cover?.buckets?.[key]) || 0);
    const clauses = measured.map((s) => {
      const b = s.land_cover?.buckets;
      const classified =
        (Number(b?.impervious_pct) || 0) + (Number(b?.vegetation_pct) || 0) + (Number(b?.bare_pct) || 0) + (Number(b?.water_pct) || 0);
      // Open-vocabulary satellite classes that fall outside the fixed buckets are counted in "other".
      if (classified < 0.05) return `${shortSiteName(s.name)} has every mapped satellite class in “other”`;
      return `${shortSiteName(s.name)} is ${pct(s, 'impervious_pct')} impervious with ${pct(s, 'vegetation_pct')} vegetation`;
    });
    out.push({
      id: 'landcover',
      lead: `Ground cover differs between the ${measured.length} Sites with satellite measurements.`,
      text: `${listClauses(clauses)}.${
        unmeasured.length > 0
          ? ` ${listClauses(unmeasured.map((s) => shortSiteName(s.name)))} ${unmeasured.length === 1 ? 'has' : 'have'} no satellite land-cover measurement.`
          : ''
      }`,
    });
  }

  return out;
}
