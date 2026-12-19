'use client';

import { useState } from 'react';

/**
 * Satellite thumbnail that hides itself gracefully when the pipeline image
 * is missing or fails to load, leaving the factual caption in place.
 */
export function SatelliteImage({ src, alt }: { src: string; alt: string }) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div className="lc-thumb lc-thumb--empty" role="img" aria-label={`${alt}: image not available`}>
        <span>Image not available</span>
      </div>
    );
  }

  return (
    <div className="lc-thumb">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={src} alt={alt} loading="lazy" decoding="async" onError={() => setFailed(true)} />
    </div>
  );
}
