import type { MethodologyBand, Tile, Zone } from './types';

/* ------------------------------------------------------------------ */
/* Thermal ramp: one continuous "desert heat" scale for every layer.   */
/* The CSS legend gradient and the MapLibre expressions share stops.   */
/* ------------------------------------------------------------------ */

export interface RampStop {
  /** Position along the scale, 0–1. */
  t: number;
  hex: string;
}

export const RAMP_STOPS: RampStop[] = [
  { t: 0, hex: '#F5E6B8' },
  { t: 0.15, hex: '#F7D27C' },
  { t: 0.3, hex: '#F6B94F' },
  { t: 0.45, hex: '#F09434' },
  { t: 0.6, hex: '#E36A2B' },
  { t: 0.75, hex: '#D0432B' },
  { t: 0.88, hex: '#9C2550' },
  { t: 1, hex: '#5B1C5E' },
];

export const RAMP_CSS = `linear-gradient(90deg, ${RAMP_STOPS.map((s) => `${s.hex} ${Math.round(s.t * 1000) / 10}%`).join(', ')})`;

export function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace('#', '');
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
  return [parseInt(full.slice(0, 2), 16), parseInt(full.slice(2, 4), 16), parseInt(full.slice(4, 6), 16)];
}

export function rgbToHex(r: number, g: number, b: number): string {
  const to = (v: number) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, '0');
  return `#${to(r)}${to(g)}${to(b)}`.toUpperCase();
}

/** Interpolate the thermal ramp at t ∈ [0, 1]. */
export function rampColor(t: number): string {
  const clamped = Math.min(1, Math.max(0, t));
  for (let i = 0; i < RAMP_STOPS.length - 1; i++) {
    const a = RAMP_STOPS[i];
    const b = RAMP_STOPS[i + 1];
    if (clamped >= a.t && clamped <= b.t) {
      const f = b.t === a.t ? 0 : (clamped - a.t) / (b.t - a.t);
      const ca = hexToRgb(a.hex);
      const cb = hexToRgb(b.hex);
      return rgbToHex(ca[0] + (cb[0] - ca[0]) * f, ca[1] + (cb[1] - ca[1]) * f, ca[2] + (cb[2] - ca[2]) * f);
    }
  }
  return RAMP_STOPS[RAMP_STOPS.length - 1].hex;
}

/* ------------------------------------------------------------------ */
/* Layers                                                              */
/* ------------------------------------------------------------------ */

export type LayerKey = 'severity' | 'temperature' | 'exceedance' | 'zones';

export interface LayerDef {
  key: LayerKey;
  label: string;
}

export const LAYERS: LayerDef[] = [
  { key: 'severity', label: 'Heat Severity Score' },
  { key: 'temperature', label: 'Snapshot temperature' },
  { key: 'exceedance', label: 'Exceedance hours' },
  { key: 'zones', label: 'Heat Zones' },
];

export const DEFAULT_LAYER: LayerKey = 'severity';

/* ------------------------------------------------------------------ */
/* Heat Zones: categorical colours, always paired with the text label  */
/* ------------------------------------------------------------------ */

export const ZONE_COLORS: Record<string, string> = {
  'Hot & Persistent': '#5B1A52',
  'Hot & Brief': '#C8322B',
  'Cooler & Persistent': '#E89A2B',
  'Cooler & Brief': '#23808A',
};

const ZONE_FALLBACK = ['#5B1A52', '#C8322B', '#E89A2B', '#23808A'];

export function zoneColor(label: string, index = 0): string {
  return ZONE_COLORS[label] ?? ZONE_FALLBACK[index % ZONE_FALLBACK.length];
}

const ZONE_SEMANTIC_ORDER = ['Hot & Persistent', 'Hot & Brief', 'Cooler & Persistent', 'Cooler & Brief'];

/** Legend order: hottest & most persistent first, by label definition. */
export function zonesInLegendOrder(zones: Zone[]): Zone[] {
  const rank = (label: string) => {
    const i = ZONE_SEMANTIC_ORDER.indexOf(label);
    return i === -1 ? ZONE_SEMANTIC_ORDER.length : i;
  };
  return [...zones].sort((a, b) => rank(a.label) - rank(b.label) || a.id - b.id);
}

/** A zone counts as populated only when at least one tile belongs to it. */
export function isZonePopulated(zone: Zone): boolean {
  return zone.tile_count > 0 && zone.mean_severity_score !== null && zone.mean_severity_score !== undefined;
}

/** Chart/table order: highest mean Heat Severity Score first, zones without tiles last. */
export function zonesBySeverity(zones: Zone[]): Zone[] {
  const value = (z: Zone) => (isZonePopulated(z) ? (z.mean_severity_score as number) : -Infinity);
  return [...zones].sort((a, b) => {
    const av = value(a);
    const bv = value(b);
    if (av === bv) return a.id - b.id;
    return bv - av;
  });
}

/* ------------------------------------------------------------------ */
/* Bands                                                               */
/* ------------------------------------------------------------------ */

export function bandColor(band: MethodologyBand, allBands: MethodologyBand[]): string {
  const max = allBands.reduce((m, b) => Math.max(m, b.max), 0) || 100;
  const mid = (band.min + Math.max(band.min, band.max)) / 2;
  return rampColor(mid / max);
}

/* ------------------------------------------------------------------ */
/* Land cover buckets                                                  */
/* ------------------------------------------------------------------ */

export interface LandCoverBucketDef {
  key: 'impervious_pct' | 'vegetation_pct' | 'bare_pct' | 'water_pct' | 'other_pct';
  label: string;
  short: string;
  color: string;
}

export const LAND_COVER_BUCKETS: LandCoverBucketDef[] = [
  { key: 'impervious_pct', label: 'Impervious surfaces', short: 'Impervious', color: '#54495C' },
  { key: 'vegetation_pct', label: 'Vegetation', short: 'Vegetation', color: '#4C8C3F' },
  { key: 'bare_pct', label: 'Bare soil', short: 'Bare soil', color: '#C9A46B' },
  { key: 'water_pct', label: 'Water', short: 'Water', color: '#4E9AC9' },
  { key: 'other_pct', label: 'Other', short: 'Other', color: '#BDB6A8' },
];

/* ------------------------------------------------------------------ */
/* Domains and ticks (derived from the bundle, never hardcoded values) */
/* ------------------------------------------------------------------ */

export interface TileDomains {
  tempMin: number;
  tempMax: number;
  exceedMin: number;
  exceedMax: number;
  /** True when every tile returned the same value (coarse catalog cell). */
  tempUniform: boolean;
  exceedUniform: boolean;
}

/**
 * Solid fills for uniform fields. Each layer gets its own fixed display
 * anchor rather than one shared flat colour, so switching layers always
 * changes the map visibly even when every tile returns the same reading.
 * These anchors are display-only; tooltips and legends show the real value.
 */
export function temperatureUniformColor(valueC: number): string {
  return rampColor((valueC - 10) / (45 - 10));
}

export function exceedanceUniformColor(hoursValue: number): string {
  return rampColor(hoursValue / 12);
}

const UNIFORM_EPSILON = 0.005;

export function computeDomains(tiles: Tile[]): TileDomains {
  let tempMin = Infinity;
  let tempMax = -Infinity;
  let exceedMin = Infinity;
  let exceedMax = -Infinity;
  for (const t of tiles) {
    if (t.snapshot_temp_c < tempMin) tempMin = t.snapshot_temp_c;
    if (t.snapshot_temp_c > tempMax) tempMax = t.snapshot_temp_c;
    if (t.exceedance_hours < exceedMin) exceedMin = t.exceedance_hours;
    if (t.exceedance_hours > exceedMax) exceedMax = t.exceedance_hours;
  }
  if (!Number.isFinite(tempMin) || !Number.isFinite(tempMax)) {
    tempMin = 0;
    tempMax = 0;
  }
  if (!Number.isFinite(exceedMin) || !Number.isFinite(exceedMax)) {
    exceedMin = 0;
    exceedMax = 0;
  }
  return {
    tempMin,
    tempMax,
    exceedMin,
    exceedMax,
    tempUniform: tempMax - tempMin < UNIFORM_EPSILON,
    exceedUniform: exceedMax - exceedMin < UNIFORM_EPSILON,
  };
}

/** Evenly spaced tick values, inclusive of both ends. */
export function linearTicks(min: number, max: number, count = 5): number[] {
  if (count < 2) return [min];
  const out: number[] = [];
  for (let i = 0; i < count; i++) out.push(min + ((max - min) * i) / (count - 1));
  return out;
}

/* ------------------------------------------------------------------ */
/* MapLibre paint expressions                                          */
/* ------------------------------------------------------------------ */

type MapExpr = unknown[];

/** Fixed 0–100 ramp so the four Heat Severity Bands sit on ramp quarters. */
export function severityExpression(): MapExpr {
  return ['interpolate', ['linear'], ['get', 'score'], ...RAMP_STOPS.flatMap((s) => [s.t * 100, s.hex])];
}

/** Ramp scaled to the data domain [min, max] of the active layer. */
export function rampExpression(prop: string, min: number, max: number): MapExpr {
  const span = max - min || 1;
  return ['interpolate', ['linear'], ['get', prop], ...RAMP_STOPS.flatMap((s) => [min + span * s.t, s.hex])];
}

export function zoneExpression(zones: Zone[]): MapExpr {
  const match: unknown[] = ['match', ['get', 'zone_id']];
  zones.forEach((z, i) => match.push(z.id, zoneColor(z.label, i)));
  match.push('#BDB6A8');
  return match;
}

/**
 * Paint value for the active layer. When every tile carries the same value
 * (a coarse catalog cell over the AOI) a scaled ramp would invent variation,
 * so the layer gets one flat colour and the legend says so.
 */
export function paintForLayer(layer: LayerKey, domains: TileDomains, zones: Zone[]): MapExpr | string {
  switch (layer) {
    case 'temperature':
      return domains.tempUniform ? temperatureUniformColor(domains.tempMin) : rampExpression('temp', domains.tempMin, domains.tempMax);
    case 'exceedance':
      return domains.exceedUniform ? exceedanceUniformColor(domains.exceedMin) : rampExpression('exceed', domains.exceedMin, domains.exceedMax);
    case 'zones':
      return zoneExpression(zones);
    case 'severity':
    default:
      return severityExpression();
  }
}
