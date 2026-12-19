import type { ReactElement } from 'react';
import { glyphFor } from '@/lib/glyphs';

/**
 * Role shapes: airport = aeroplane, capitol = dome and columns,
 * amusement park = ferris wheel, reference point = hollow ring. Shape tells
 * you what kind of place it is; the thermal colours on the map are reserved
 * for heat values. Markup lives in lib/glyphs.ts and is shared with the
 * MapLibre markers.
 */
export function PinBadge({ kind, size = 20 }: { kind: string; size?: number }): ReactElement {
  const glyph = Math.round(size * 0.6);
  return (
    <span
      aria-hidden="true"
      className={kind === 'reference' ? 'pin-badge pin-badge--ref' : 'pin-badge'}
      style={{ width: size, height: size }}
    >
      <svg width={glyph} height={glyph} viewBox="0 0 12 12" focusable="false" dangerouslySetInnerHTML={{ __html: glyphFor(kind) }} />
    </span>
  );
}
