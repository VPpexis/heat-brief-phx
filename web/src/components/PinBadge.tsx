import type { ReactElement } from 'react';

/**
 * Role shapes: school = square, park = circle, transit = diamond,
 * reference point = hollow ring. Shape tells you what kind of place it is;
 * the thermal colours on the map are reserved for heat values.
 */
export function roleShape(role: string): ReactElement {
  switch (role) {
    case 'school':
      return <rect x="1.4" y="1.4" width="9.2" height="9.2" rx="1.2" fill="currentColor" />;
    case 'park':
      return <circle cx="6" cy="6" r="4.9" fill="currentColor" />;
    case 'transit':
      return <path d="M6 0.5 11.5 6 6 11.5 0.5 6Z" fill="currentColor" />;
    case 'reference':
      return <circle cx="6" cy="6" r="3.5" fill="none" stroke="currentColor" strokeWidth="2.1" />;
    default:
      return <circle cx="6" cy="6" r="3.2" fill="currentColor" />;
  }
}

export function PinBadge({ kind, size = 20 }: { kind: string; size?: number }) {
  const glyph = Math.round(size * 0.56);
  return (
    <span
      aria-hidden="true"
      className={kind === 'reference' ? 'pin-badge pin-badge--ref' : 'pin-badge'}
      style={{ width: size, height: size }}
    >
      <svg width={glyph} height={glyph} viewBox="0 0 12 12" focusable="false">
        {roleShape(kind)}
      </svg>
    </span>
  );
}
