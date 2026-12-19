/**
 * Formatting helpers. Everything is deterministic and UTC/en-US based so server
 * and client renders match and the static build does not depend on the host timezone.
 */

export const cToF = (c: number): number => (c * 9) / 5 + 32;
export const fToC = (f: number): number => ((f - 32) * 5) / 9;

/** Fixed-decimal number without negative zero. */
export function num(value: number, digits = 1): string {
  if (!Number.isFinite(value)) return '—';
  const s = value.toFixed(digits);
  return /^-0(\.0+)?$/.test(s) ? s.slice(1) : s;
}

export interface TempText {
  /** °C first, primary unit. */
  c: string;
  /** °F secondary. */
  f: string;
  /** Convenience "38.5 °C (101.3 °F)". */
  pair: string;
}

export function temp(celsius: number, digits = 1): TempText {
  const c = `${num(celsius, digits)} °C`;
  const f = `${num(cToF(celsius), digits)} °F`;
  return { c, f, pair: `${c} (${f})` };
}

export function tempFromF(fahrenheit: number, digits = 1): TempText {
  return temp(fToC(fahrenheit), digits);
}

export function hours(value: number, digits = 1): string {
  return `${num(value, digits)} h`;
}

export function score(value: number): string {
  return num(value, 1);
}

export function percent(value: number, digits = 1): string {
  return `${num(value, digits)}%`;
}

export function meters(value: number): { m: string; ft: string; pair: string } {
  const m = `${fmtInt(Math.round(value))} m`;
  const ft = `${fmtInt(Math.round(value * 3.28084))} ft`;
  return { m, ft, pair: `${m} (${ft})` };
}

export function wm2(value: number): string {
  return `${fmtInt(Math.round(value))} W/m²`;
}

export function fmtInt(value: number): string {
  if (!Number.isFinite(value)) return '—';
  return Math.round(value).toLocaleString('en-US');
}

export function km2(value: number): string {
  return `${num(value, 2)} km²`;
}

export function latLon(lat: number, lon: number, digits = 4): string {
  const ns = lat >= 0 ? 'N' : 'S';
  const ew = lon >= 0 ? 'E' : 'W';
  return `${Math.abs(lat).toFixed(digits)}° ${ns}, ${Math.abs(lon).toFixed(digits)}° ${ew}`;
}

export function latLonPlain(lat: number, lon: number, digits = 4): string {
  return `${lat >= 0 ? '' : '−'}${Math.abs(lat).toFixed(digits)}°, ${lon >= 0 ? '' : '−'}${Math.abs(lon).toFixed(digits)}°`;
}

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

export function parseIsoDate(iso: string): Date | null {
  const m = DATE_RE.exec(iso.trim().slice(0, 10));
  if (!m) return null;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  return Number.isNaN(d.getTime()) ? null : d;
}

export type DateStyle = 'long' | 'weekday' | 'short';

export function fmtDate(iso: string, style: DateStyle = 'long'): string {
  const d = parseIsoDate(iso);
  if (!d) return iso;
  const opts: Intl.DateTimeFormatOptions =
    style === 'weekday'
      ? { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }
      : style === 'short'
        ? { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }
        : { month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' };
  return new Intl.DateTimeFormat('en-US', opts).format(d);
}

/** Fetched / generated timestamps in UTC, e.g. "Dec 19, 2026, 15:02 UTC". */
export function fmtTimestampUtc(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const text = new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone: 'UTC',
  }).format(d);
  return `${text} UTC`;
}

/** "Environmental and urban" from ["environmental", "urban"]. */
export function listSentence(items: string[]): string {
  const parts = items.filter(Boolean).map((s) => s.trim());
  if (parts.length === 0) return '';
  if (parts.length === 1) return parts[0];
  if (parts.length === 2) return `${parts[0]} and ${parts[1]}`;
  return `${parts.slice(0, -1).join(', ')}, and ${parts[parts.length - 1]}`;
}

export function sentenceCase(s: string): string {
  const t = s.trim();
  if (!t) return t;
  return t.charAt(0).toUpperCase() + t.slice(1);
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${fmtInt(count)} ${count === 1 ? one : many}`;
}

/** "Sep 20" — the day/month line on a Study Date tab. */
export function fmtDayMonth(iso: string): string {
  const d = parseIsoDate(iso);
  if (!d) return iso;
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(d);
}

/** "A, B and C" (or "A and B"). */
export function listWords(parts: string[]): string {
  const items = parts.filter(Boolean);
  if (items.length <= 1) return items.join('');
  if (items.length === 2) return `${items[0]} and ${items[1]}`;
  return `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;
}

/**
 * "Sep 20 in 2023, 2024 and 2025" when every Study Date shares a day and
 * month; otherwise the full short dates. Used for the hero metadata row.
 */
export function studyDatesLine(dates: Array<{ iso: string; label: string }>): string {
  if (dates.length === 0) return '';
  const day = fmtDayMonth(dates[0].iso);
  if (dates.every((d) => fmtDayMonth(d.iso) === day)) {
    return `${day} in ${listWords(dates.map((d) => d.label))}`;
  }
  return listWords(dates.map((d) => fmtDate(d.iso, 'short')));
}

/**
 * Compact Site name for map pins, the map key and tight table cells; the
 * ledger and print brief keep the full Site name. Display-only rules:
 *  - keep the part before " / " and drop parentheticals
 *  - drop a leading city or state qualifier ("Phoenix ", "Arizona ") when more words follow
 *  - shorten "International Airport" to "Airport"
 *  - drop a trailing "Amusement Park" when a proper name remains
 * e.g. "Phoenix Sky Harbor International Airport" -> "Sky Harbor Airport",
 *      "Arizona State Capitol" -> "State Capitol",
 *      "Enchanted Island Amusement Park" -> "Enchanted Island".
 */
export function shortSiteName(name: string): string {
  return name
    .split(' / ')[0]
    .replace(/\s*\([^)]*\)\s*/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/^(Phoenix|Arizona)\s+(?=\S)/i, '')
    .replace(/\s+International\s+Airport$/i, ' Airport')
    .replace(/\s+Amusement Park$/i, '')
    .trim();
}

/** Range label for a methodology band, e.g. "0 to <25", "75 to 100". */
export function bandRange(band: { min: number; max: number }, isLast: boolean): string {
  return isLast ? `${band.min} to ${band.max}` : `${band.min} to <${band.max}`;
}
