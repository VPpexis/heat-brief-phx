/**
 * Site role glyphs, shared by the React badges (map key, ledger, pins) and
 * the MapLibre HTML markers so both always draw the same mark.
 *
 * Shape tells you what kind of place a Site is; the marks stay ink-on-sheet
 * or sheet-on-ink. Thermal colours are reserved for heat values on the map.
 *
 *   airport        aeroplane silhouette
 *   capitol        dome, pediment and columns
 *   amusement_park ferris wheel
 *   reference      hollow ring (only drawn when a bundle carries Reference Points)
 *
 * Markup is static local SVG (no user or bundle content) for a 12×12 viewBox.
 */

export const PIN_GLYPHS: Record<string, string> = {
  airport:
    '<path d="M6 0.35 7.15 4.25 11.65 6.55 11.65 7.9 7.1 6.35 6.65 9.85 8.45 11.15 8.45 12 6 11.3 3.55 12 3.55 11.15 5.35 9.85 4.9 6.35 0.35 7.9 0.35 6.55 4.85 4.25Z" fill="currentColor"/>',
  capitol:
    '<rect x="5.45" y="0.25" width="1.1" height="1.55" fill="currentColor"/>' +
    '<path d="M3.45 4.1a2.55 1.95 0 0 1 5.1 0Z" fill="currentColor"/>' +
    '<path d="M1.15 6.35 6 3.85l4.85 2.5Z" fill="currentColor"/>' +
    '<rect x="2.05" y="6.85" width="1.5" height="3.35" fill="currentColor"/>' +
    '<rect x="4.15" y="6.85" width="1.5" height="3.35" fill="currentColor"/>' +
    '<rect x="6.35" y="6.85" width="1.5" height="3.35" fill="currentColor"/>' +
    '<rect x="8.45" y="6.85" width="1.5" height="3.35" fill="currentColor"/>' +
    '<rect x="1.15" y="10.5" width="9.7" height="1.15" fill="currentColor"/>',
  amusement_park:
    '<circle cx="6" cy="5.5" r="4.3" fill="none" stroke="currentColor" stroke-width="1.25"/>' +
    '<path d="M6 5.5V1.2M6 5.5l3.05-2.15M6 5.5 2.95 3.35M6 5.5v3.2M6 5.5 3.85 9.05M6 5.5l2.15 3.55" fill="none" stroke="currentColor" stroke-width="0.9"/>' +
    '<circle cx="6" cy="5.5" r="1.2" fill="currentColor"/>' +
    '<path d="M3.25 11.5 6 9.3l2.75 2.2Z" fill="currentColor"/>',
  reference: '<circle cx="6" cy="6" r="3.5" fill="none" stroke="currentColor" stroke-width="2.1"/>',
  default: '<circle cx="6" cy="6" r="3.2" fill="currentColor"/>',
};

export function glyphFor(role: string): string {
  return PIN_GLYPHS[role] ?? PIN_GLYPHS.default;
}

/** Inline SVG string for DOM-only contexts (MapLibre HTML markers). */
export function pinSvg(role: string, size = 13): string {
  return `<svg width="${size}" height="${size}" viewBox="0 0 12 12" aria-hidden="true" focusable="false">${glyphFor(role)}</svg>`;
}
