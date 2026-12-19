'use client';

import { useHeatBriefUi } from './HeatBriefUi';

export function ZoneShowButton() {
  const { showLayerOnMap } = useHeatBriefUi();
  return (
    <button type="button" className="link-btn" onClick={() => showLayerOnMap('zones')}>
      Show Heat Zones on the map
    </button>
  );
}
