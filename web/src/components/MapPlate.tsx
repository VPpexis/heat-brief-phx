'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { GeoJSONSource, LngLatBoundsLike, Map as MapLibreMap, MapLayerMouseEvent, StyleSpecification } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import type { Aoi, MethodologyBand, PolygonGeometry, ReferencePoint, Site, Tile, Zone } from '@/lib/types';
import {
  LAYERS,
  bandColor,
  computeDomains,
  linearTicks,
  paintForLayer,
  temperatureUniformColor,
  exceedanceUniformColor,
  zoneColor,
  zonesInLegendOrder,
  type LayerKey,
} from '@/lib/scales';
import { coverageFrame } from '@/lib/coverage';
import { summarizeField } from '@/lib/findings';
import { bandRange, cToF, fmtDate, fmtInt, hours, latLon, num, plural, score, shortSiteName, temp } from '@/lib/format';
import { pinSvg } from '@/lib/glyphs';
import { useHeatBriefUi } from './HeatBriefUi';
import { PinBadge } from './PinBadge';

/* ------------------------------------------------------------------ */
/* Basemap: keyless Esri World Light Gray Base raster tiles.           */
/* Light, low-chroma and labelled, so the thermal tiles own the colour. */
/* (CARTO's keyless raster endpoint now watermarks tiles without a key.)*/
/* ------------------------------------------------------------------ */

const BASEMAP_TILES = [
  'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
];
const BASEMAP_ATTRIBUTION =
  'Tiles &copy; <a href="https://www.esri.com/" rel="noreferrer">Esri</a> — Esri, HERE, Garmin, &copy; <a href="https://www.openstreetmap.org/copyright" rel="noreferrer">OpenStreetMap</a> contributors, and the GIS User Community';
const BASEMAP_MAX_ZOOM = 16;

const WORKER_URL = '/maplibre/maplibre-gl-worker.mjs';

/** Rows per page in the tile data table; 5,000+ rows at once stalls the DOM. */
const TILE_PAGE_SIZE = 200;

type BoundsPair = [[number, number], [number, number]];

interface TileFeatureCollection {
  type: 'FeatureCollection';
  features: Array<{
    type: 'Feature';
    properties: {
      id: string;
      score: number;
      temp: number;
      exceed: number;
      zone_id: number;
      zone_label: string;
      band: string;
    };
    geometry: PolygonGeometry;
  }>;
}

/** GeoJSON handed to the `tiles` source; rebuilt whenever the Study Date changes. */
function tileFeatures(tiles: Tile[]): TileFeatureCollection {
  return {
    type: 'FeatureCollection',
    features: tiles.map((t) => ({
      type: 'Feature',
      properties: {
        id: t.id,
        score: t.severity_score,
        temp: t.snapshot_temp_c,
        exceed: t.exceedance_hours,
        zone_id: t.zone_id,
        zone_label: t.zone_label,
        band: t.severity_band,
      },
      geometry: t.geometry,
    })),
  };
}

function boundsKey(bounds: BoundsPair): string {
  return `${bounds[0][0].toFixed(5)},${bounds[0][1].toFixed(5)}|${bounds[1][0].toFixed(5)},${bounds[1][1].toFixed(5)}`;
}

/** Pan limit: the returned coverage padded 90% on every side, so the reader cannot get lost. */
function paddedMaxBounds(bounds: BoundsPair): LngLatBoundsLike {
  const [[west, south], [east, north]] = bounds;
  const padLon = Math.max(east - west, 0.004) * 0.9;
  const padLat = Math.max(north - south, 0.004) * 0.9;
  return [
    [west - padLon, south - padLat],
    [east + padLon, north + padLat],
  ];
}

/* ------------------------------------------------------------------ */
/* Collision-aware pin labels                                          */
/* ------------------------------------------------------------------ */

type Placement = 'right' | 'left' | 'top' | 'bottom' | 'top-right' | 'bottom-right' | 'top-left' | 'bottom-left';

interface Rect {
  l: number;
  t: number;
  r: number;
  b: number;
}

interface PinEntry {
  id: string;
  kind: 'site' | 'reference';
  el: HTMLElement;
  label: HTMLElement | null;
  lon: number;
  lat: number;
  w: number;
  h: number;
  candidates: Placement[];
}

const SITE_CANDIDATES: Placement[] = ['right', 'left', 'top', 'bottom', 'top-right', 'bottom-right', 'top-left', 'bottom-left'];
const REF_CANDIDATES: Placement[] = ['bottom', 'top', 'left', 'right', 'bottom-left', 'bottom-right', 'top-left', 'top-right'];
const PIN_HALF = 17;
const LABEL_PAD = 6;
const LABEL_GAP = 4;

function labelRect(c: Placement, x: number, y: number, w: number, h: number): Rect {
  switch (c) {
    case 'right':
      return { l: x + 24, t: y - h / 2, r: x + 24 + w, b: y + h / 2 };
    case 'left':
      return { l: x - 24 - w, t: y - h / 2, r: x - 24, b: y + h / 2 };
    case 'top':
      return { l: x - w / 2, t: y - 24 - h, r: x + w / 2, b: y - 24 };
    case 'bottom':
      return { l: x - w / 2, t: y + 24, r: x + w / 2, b: y + 24 + h };
    case 'top-right':
      return { l: x + 8, t: y - 24 - h, r: x + 8 + w, b: y - 24 };
    case 'bottom-right':
      return { l: x + 8, t: y + 24, r: x + 8 + w, b: y + 24 + h };
    case 'top-left':
      return { l: x - 8 - w, t: y - 24 - h, r: x - 8, b: y - 24 };
    case 'bottom-left':
      return { l: x - 8 - w, t: y + 24, r: x - 8, b: y + 24 + h };
  }
}

function overlaps(a: Rect, b: Rect, gap: number): boolean {
  return a.l < b.r + gap && a.r > b.l - gap && a.t < b.b + gap && a.b > b.t - gap;
}

/* ------------------------------------------------------------------ */
/* Component                                                           */
/* ------------------------------------------------------------------ */

export interface MapPlateProps {
  aoi: Aoi;
  sites: Site[];
  referencePoints: ReferencePoint[];
  bands: MethodologyBand[];
  thresholdC: number;
  exceedanceDirection: string;
  snapshotTimeLocal: string;
  timezoneLabel: string;
}

interface HoverState {
  tileId: string;
  x: number;
  y: number;
}

export function MapPlate({
  aoi,
  sites,
  referencePoints,
  bands,
  thresholdC,
  exceedanceDirection,
  snapshotTimeLocal,
  timezoneLabel,
}: MapPlateProps) {
  const { layer, setLayer, selectedSiteId, registerMapApi, selectSiteFromMap, observation, studyDate } = useHeatBriefUi();
  // Tiles and zones follow the selected Study Date; the map itself is never remounted.
  const { tiles, zones } = observation;
  const studyDateLabel = fmtDate(studyDate, 'short');
  const studyDateLong = fmtDate(studyDate, 'long');

  const domains = useMemo(() => computeDomains(tiles), [tiles]);
  const frame = useMemo(() => coverageFrame(tiles, aoi, sites, referencePoints), [tiles, aoi, sites, referencePoints]);
  const field = useMemo(() => summarizeField(tiles, zones), [tiles, zones]);
  const tileById = useMemo(() => new Map(tiles.map((t) => [t.id, t])), [tiles]);
  const sortedTiles = useMemo(() => [...tiles].sort((a, b) => b.severity_score - a.severity_score), [tiles]);

  const uniformNotice = field.uniformField
    ? `Uniform heat field: all ${plural(field.tileCount, 'tile')} returned Snapshot ${temp(domains.tempMin, 2).pair} and Exceedance ${hours(
        domains.exceedMin,
        1,
      )}, so every tile scores ${score(field.scoreMin)}${field.bandsPresent.length === 1 ? ` (${field.bandsPresent[0]})` : ''}. Layer ramps still show the full scale.`
    : null;

  const wrapRef = useRef<HTMLDivElement>(null);
  const hostRef = useRef<HTMLDivElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const pinsRef = useRef<PinEntry[]>([]);
  const labelRafRef = useRef<number | null>(null);
  const popRafRef = useRef<number | null>(null);
  const reducedRef = useRef(false);
  const pendingPinFocusRef = useRef<string | null>(null);
  const selectedTileIdRef = useRef<string | null>(null);
  const fittedBoundsRef = useRef<string | null>(null);

  // Refs carry live values into the map lifecycle (created once) and map events.
  const tilesRef = useRef(tiles);
  tilesRef.current = tiles;
  const frameRef = useRef(frame);
  frameRef.current = frame;
  const aoiRef = useRef(aoi);
  aoiRef.current = aoi;
  const referencePointsRef = useRef(referencePoints);
  referencePointsRef.current = referencePoints;
  const domainsRef = useRef(domains);
  domainsRef.current = domains;
  const zonesRef = useRef(zones);
  zonesRef.current = zones;
  const layerRef = useRef<LayerKey>(layer);
  layerRef.current = layer;
  const tileByIdRef = useRef(tileById);
  tileByIdRef.current = tileById;
  const sitesRef = useRef(sites);
  sitesRef.current = sites;

  const [ready, setReady] = useState(false);
  const [mapFailed, setMapFailed] = useState(false);
  const [basemapFailed, setBasemapFailed] = useState(false);
  const [selectedTileId, setSelectedTileId] = useState<string | null>(null);
  const [hover, setHover] = useState<HoverState | null>(null);
  // The tile table can hold thousands of rows; render rows on first open and page them.
  const [tableOpen, setTableOpen] = useState(false);
  const [tablePage, setTablePage] = useState(0);
  const tableScrollerRef = useRef<HTMLDivElement>(null);

  const selectedTile = selectedTileId ? (tileById.get(selectedTileId) ?? null) : null;
  const hoverTile = hover ? (tileById.get(hover.tileId) ?? null) : null;

  /* ---------------- tile table paging ---------------- */

  const tilePageCount = Math.max(1, Math.ceil(sortedTiles.length / TILE_PAGE_SIZE));
  const tilePage = Math.min(tablePage, tilePageCount - 1);
  const tilePageStart = tilePage * TILE_PAGE_SIZE;
  const tilePageRows = sortedTiles.slice(tilePageStart, tilePageStart + TILE_PAGE_SIZE);
  const tilePageEnd = tilePageStart + tilePageRows.length;

  const goToTilePage = (next: number) => {
    const clamped = Math.min(Math.max(0, next), tilePageCount - 1);
    setTablePage(clamped);
    if (tableScrollerRef.current) tableScrollerRef.current.scrollTop = 0;
  };

  /* ---------------- geometry helpers (stable, ref based) ---------------- */

  const layoutLabels = useCallback(() => {
    const map = mapRef.current;
    const wrap = wrapRef.current;
    if (!map || !wrap) return;
    const cw = wrap.clientWidth;
    const ch = wrap.clientHeight;
    const pins = pinsRef.current;
    if (pins.length === 0) return;

    const obstacles: Rect[] = [];
    const points = pins.map((p) => {
      const pt = map.project([p.lon, p.lat]);
      obstacles.push({ l: pt.x - PIN_HALF, t: pt.y - PIN_HALF, r: pt.x + PIN_HALF, b: pt.y + PIN_HALF });
      return { p, x: pt.x, y: pt.y };
    });

    for (const { p, x, y } of points) {
      if (!p.label || p.w === 0) continue;
      let chosen: Placement | null = null;
      for (const cand of p.candidates) {
        const r = labelRect(cand, x, y, p.w, p.h);
        if (r.l < LABEL_PAD || r.t < LABEL_PAD || r.r > cw - LABEL_PAD || r.b > ch - LABEL_PAD) continue;
        if (obstacles.some((o) => overlaps(o, r, LABEL_GAP))) continue;
        chosen = cand;
        obstacles.push(r);
        break;
      }
      p.label.dataset.placement = chosen ?? 'hidden';
    }
  }, []);

  const scheduleLayout = useCallback(() => {
    if (labelRafRef.current != null) return;
    labelRafRef.current = window.requestAnimationFrame(() => {
      labelRafRef.current = null;
      layoutLabels();
    });
  }, [layoutLabels]);

  const measurePins = useCallback(() => {
    const pins = pinsRef.current;
    for (const p of pins) {
      if (p.label) p.label.dataset.placement = 'right';
    }
    for (const p of pins) {
      if (p.label) {
        p.w = p.label.offsetWidth;
        p.h = p.label.offsetHeight;
      }
    }
  }, []);

  const positionPopover = useCallback(() => {
    const pop = popoverRef.current;
    const map = mapRef.current;
    const wrap = wrapRef.current;
    const id = selectedTileIdRef.current;
    if (!pop || !map || !wrap || !id) return;
    const tile = tileByIdRef.current.get(id);
    if (!tile) return;
    const pt = map.project([tile.centroid.lon, tile.centroid.lat]);
    const cw = wrap.clientWidth;
    const ch = wrap.clientHeight;
    const pw = pop.offsetWidth;
    const ph = pop.offsetHeight;
    const maxX = Math.max(8, cw - pw - 8);
    const x = Math.min(Math.max(pt.x - pw / 2, 8), maxX);
    let y = pt.y - ph - 18;
    if (y < 8) y = pt.y + 18;
    const maxY = Math.max(8, ch - ph - 8);
    y = Math.min(Math.max(y, 8), maxY);
    pop.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  }, []);

  const schedulePopover = useCallback(() => {
    if (popRafRef.current != null) return;
    popRafRef.current = window.requestAnimationFrame(() => {
      popRafRef.current = null;
      positionPopover();
    });
  }, [positionPopover]);

  /* ---------------- framing ---------------- */

  const fitToFrame = useCallback((target: BoundsPair, animate: boolean) => {
    const map = mapRef.current;
    if (!map) return;
    const narrow = (wrapRef.current?.clientWidth ?? 800) < 540;
    const pad = narrow ? 14 : 28;
    const reduced = reducedRef.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    map.fitBounds(target, {
      padding: { top: pad, bottom: pad + 4, left: pad, right: pad },
      duration: animate && !reduced ? 450 : 0,
      essential: true,
    });
  }, []);

  /* ---------------- map lifecycle ---------------- */

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    let cancelled = false;
    let map: MapLibreMap | null = null;
    let cleanup: Array<() => void> = [];

    // Values read once when the map is created. Later Study Date changes reach
    // the map through GeoJSONSource.setData in the update effect below.
    const firstTiles = tilesRef.current;
    const firstFrame = frameRef.current;
    const firstAoi = aoiRef.current;
    const firstSites = sitesRef.current;
    const firstReferencePoints = referencePointsRef.current;
    const createdBoundsKey = boundsKey(firstFrame.bounds);
    fittedBoundsRef.current = createdBoundsKey;

    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    reducedRef.current = mq.matches;
    const onMq = () => {
      reducedRef.current = mq.matches;
    };
    mq.addEventListener('change', onMq);
    cleanup.push(() => mq.removeEventListener('change', onMq));

    (async () => {
      try {
        const maplibregl = await import('maplibre-gl');
        if (cancelled) return;

        maplibregl.setWorkerUrl(WORKER_URL);

        const bounds = firstFrame.bounds;
        const narrow = (wrapRef.current?.clientWidth ?? 800) < 540;
        const pad = narrow ? 14 : 28;
        const maxBounds = paddedMaxBounds(bounds);
        const initialColor = paintForLayer(layerRef.current, domainsRef.current, zonesRef.current);

        const style: StyleSpecification = {
          version: 8,
          name: 'Heat Brief PHX survey plate',
          sources: {
            basemap: {
              type: 'raster',
              tiles: BASEMAP_TILES,
              tileSize: 256,
              maxzoom: BASEMAP_MAX_ZOOM,
              attribution: BASEMAP_ATTRIBUTION,
            },
            aoi: {
              type: 'geojson',
              data: { type: 'Feature', properties: {}, geometry: firstFrame.geometry as never },
            },
            tiles: {
              type: 'geojson',
              data: tileFeatures(firstTiles) as never,
            },
          },
          layers: [
            {
              id: 'basemap',
              type: 'raster',
              source: 'basemap',
              paint: { 'raster-opacity': 1, 'raster-fade-duration': 160 },
            },
            {
              id: 'tiles-fill',
              type: 'fill',
              source: 'tiles',
              paint: {
                'fill-color': initialColor as never,
                'fill-opacity': 0.95,
                'fill-color-transition': { duration: 0, delay: 0 },
              },
            },
            {
              id: 'tiles-stroke',
              type: 'line',
              source: 'tiles',
              layout: { 'line-join': 'round' },
              paint: { 'line-color': 'rgba(43, 27, 51, 0.26)', 'line-width': 0.7 },
            },
            {
              id: 'tile-selected-casing',
              type: 'line',
              source: 'tiles',
              filter: ['==', ['get', 'id'], ''],
              layout: { 'line-join': 'round' },
              paint: { 'line-color': '#FBF9F3', 'line-width': 5.5 },
            },
            {
              id: 'tile-selected',
              type: 'line',
              source: 'tiles',
              filter: ['==', ['get', 'id'], ''],
              layout: { 'line-join': 'round' },
              paint: { 'line-color': '#2B1B33', 'line-width': 2.5 },
            },
            {
              id: 'aoi-casing',
              type: 'line',
              source: 'aoi',
              layout: { 'line-join': 'miter' },
              paint: { 'line-color': '#FBF9F3', 'line-width': 5.5 },
            },
            {
              id: 'aoi-line',
              type: 'line',
              source: 'aoi',
              layout: { 'line-join': 'miter' },
              paint: { 'line-color': '#2B1B33', 'line-width': 2.4 },
            },
          ],
        };

        map = new maplibregl.Map({
          container: host,
          style,
          bounds,
          fitBoundsOptions: { padding: { top: pad, bottom: pad + 4, left: pad, right: pad }, duration: 0 },
          maxBounds,
          minZoom: 11,
          maxZoom: 17.5,
          attributionControl: { compact: false },
          maplibreLogo: false,
          dragRotate: false,
          pitchWithRotate: false,
          touchPitch: false,
          scrollZoom: false,
          renderWorldCopies: false,
          refreshExpiredTiles: false,
          canvasContextAttributes: { antialias: true },
        });
        mapRef.current = map;

        const m = map;
        m.touchZoomRotate.disableRotation();
        m.addControl(new maplibregl.ScaleControl({ maxWidth: 104, unit: 'metric' }), 'bottom-left');

        const canvas = m.getCanvas();
        canvas.setAttribute('aria-label', `Heat map of ${firstAoi.name}. Arrow keys pan the map; plus and minus zoom.`);

        /* ----- pins ----- */
        const pins: PinEntry[] = [];
        for (const site of firstSites) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = `pin pin--site pin--${site.role}`;
          btn.setAttribute('aria-label', `${site.name}, ${site.role_label}. Opens this Site in the comparison below.`);
          btn.setAttribute('aria-pressed', 'false');

          const mark = document.createElement('span');
          mark.className = 'pin-mark';
          mark.setAttribute('aria-hidden', 'true');
          mark.innerHTML = pinSvg(site.role);

          const label = document.createElement('span');
          label.className = 'pin-label';
          label.dataset.placement = 'right';
          label.textContent = shortSiteName(site.name);

          btn.append(mark, label);
          btn.addEventListener('click', (ev) => {
            ev.stopPropagation();
            selectSiteFromMap(site.id);
          });

          new maplibregl.Marker({ element: btn, anchor: 'center' })
            .setLngLat([site.coordinates.lon, site.coordinates.lat])
            .addTo(m);

          pins.push({
            id: site.id,
            kind: 'site',
            el: btn,
            label,
            lon: site.coordinates.lon,
            lat: site.coordinates.lat,
            w: 0,
            h: 0,
            candidates: SITE_CANDIDATES,
          });
        }
        for (const rp of firstReferencePoints) {
          const el = document.createElement('div');
          el.className = 'pin pin--ref';
          el.setAttribute('role', 'img');
          el.setAttribute('aria-label', `Reference Point, ${rp.name}. Shown for context only; not a measured Site.`);

          const mark = document.createElement('span');
          mark.className = 'pin-mark';
          mark.setAttribute('aria-hidden', 'true');
          mark.innerHTML = pinSvg('reference');

          const label = document.createElement('span');
          label.className = 'pin-label';
          label.dataset.placement = 'bottom';
          label.textContent = rp.name;

          el.append(mark, label);
          new maplibregl.Marker({ element: el, anchor: 'center' })
            .setLngLat([rp.coordinates.lon, rp.coordinates.lat])
            .addTo(m);

          pins.push({
            id: rp.id,
            kind: 'reference',
            el,
            label,
            lon: rp.coordinates.lon,
            lat: rp.coordinates.lat,
            w: 0,
            h: 0,
            candidates: REF_CANDIDATES,
          });
        }
        pinsRef.current = pins;

        /* ----- feature interaction ----- */
        const propsOf = (e: MapLayerMouseEvent): Record<string, unknown> => {
          const f = e.features?.[0];
          const p = f?.properties as unknown;
          return p && typeof p === 'object' ? (p as Record<string, unknown>) : {};
        };

        m.on('click', 'tiles-fill', (e) => {
          const id = propsOf(e).id;
          if (typeof id === 'string' && id) setSelectedTileId(id);
        });
        m.on('mousemove', 'tiles-fill', (e) => {
          const id = propsOf(e).id;
          if (typeof id !== 'string' || !id) return;
          setHover({ tileId: id, x: e.point.x, y: e.point.y });
        });
        m.on('mouseenter', 'tiles-fill', () => {
          m.getCanvas().style.cursor = 'pointer';
        });
        m.on('mouseleave', 'tiles-fill', () => {
          m.getCanvas().style.cursor = '';
          setHover(null);
        });
        m.on('click', (e) => {
          const hits = m.queryRenderedFeatures(e.point, { layers: ['tiles-fill'] });
          if (hits.length === 0) setSelectedTileId(null);
        });
        m.on('movestart', () => setHover(null));

        m.on('error', (ev) => {
          const err = ev as unknown as { sourceId?: string; error?: { message?: string } };
          if (err.sourceId === 'basemap') {
            setBasemapFailed(true);
          } else if (/webgl/i.test(err.error?.message ?? '')) {
            setMapFailed(true);
          }
        });

        m.on('load', () => {
          if (cancelled) return;
          m.resize();
          measurePins();
          layoutLabels();
          // If the Study Date changed while the map was loading, adopt its framing now.
          const liveFrame = frameRef.current;
          if (boundsKey(liveFrame.bounds) !== createdBoundsKey) {
            fittedBoundsRef.current = boundsKey(liveFrame.bounds);
            m.fitBounds(liveFrame.bounds, {
              padding: { top: pad, bottom: pad + 4, left: pad, right: pad },
              duration: 0,
            });
          }
          setReady(true);
          const pending = pendingPinFocusRef.current;
          if (pending) {
            pendingPinFocusRef.current = null;
            const site = sitesRef.current.find((s) => s.id === pending);
            if (site) {
              m.easeTo({
                center: [site.coordinates.lon, site.coordinates.lat],
                zoom: Math.max(m.getZoom(), 16.2),
                duration: reducedRef.current ? 0 : 650,
                essential: true,
              });
            }
          }
          // Label widths can change once the web fonts finish loading.
          if (document.fonts?.ready) {
            document.fonts.ready.then(() => {
              if (cancelled) return;
              measurePins();
              layoutLabels();
            });
          }
        });

        m.on('move', () => {
          scheduleLayout();
          schedulePopover();
        });
        m.on('resize', () => {
          scheduleLayout();
          schedulePopover();
        });
        const onWinResize = () => {
          scheduleLayout();
          schedulePopover();
        };
        window.addEventListener('resize', onWinResize);

        cleanup.push(() => {
          window.removeEventListener('resize', onWinResize);
          pinsRef.current = [];
        });
      } catch (err) {
        console.error('[heat-brief] map failed to start', err);
        if (!cancelled) setMapFailed(true);
      }
    })();

    return () => {
      cancelled = true;
      for (const fn of cleanup) fn();
      cleanup = [];
      if (labelRafRef.current != null) window.cancelAnimationFrame(labelRafRef.current);
      if (popRafRef.current != null) window.cancelAnimationFrame(popRafRef.current);
      map?.remove();
      mapRef.current = null;
    };
    // Data props are fixed for the life of the static page; refs carry live values.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* ---------------- Study Date data: tiles + coverage outline ---------------- */

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    try {
      const tileSource = map.getSource('tiles') as GeoJSONSource | undefined;
      if (tileSource) tileSource.setData(tileFeatures(tiles) as never);
      const aoiSource = map.getSource('aoi') as GeoJSONSource | undefined;
      if (aoiSource) aoiSource.setData({ type: 'Feature', properties: {}, geometry: frame.geometry } as never);
      map.setMaxBounds(paddedMaxBounds(frame.bounds));
      const key = boundsKey(frame.bounds);
      if (fittedBoundsRef.current && fittedBoundsRef.current !== key) {
        fittedBoundsRef.current = key;
        fitToFrame(frame.bounds, true);
      } else if (!fittedBoundsRef.current) {
        fittedBoundsRef.current = key;
      }
    } catch (err) {
      console.warn('[heat-brief] could not show this Study Date on the map', err);
    }
  }, [ready, tiles, frame, fitToFrame]);

  // A tile selected on one Study Date may not exist on another; drop it quietly.
  useEffect(() => {
    setSelectedTileId((current) => (current && tileById.has(current) ? current : null));
    setHover(null);
    setTablePage(0);
    if (tableScrollerRef.current) tableScrollerRef.current.scrollTop = 0;
  }, [tileById]);

  /* ---------------- layer paint ---------------- */

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const reduced = reducedRef.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const duration = reduced ? 0 : 260;
    try {
      map.setPaintProperty('tiles-fill', 'fill-color-transition', { duration, delay: 0 });
      map.setPaintProperty('tiles-fill', 'fill-color', paintForLayer(layer, domains, zones) as never);
    } catch (err) {
      console.warn('[heat-brief] could not switch map layer', err);
    }
  }, [layer, ready, domains, zones]);

  /* ---------------- selection: highlight tile + popover ---------------- */

  useEffect(() => {
    selectedTileIdRef.current = selectedTileId;
    const map = mapRef.current;
    if (map && map.getLayer('tile-selected') && map.getLayer('tile-selected-casing')) {
      const filter = ['==', ['get', 'id'], selectedTileId ?? ''] as never;
      map.setFilter('tile-selected', filter);
      map.setFilter('tile-selected-casing', filter);
    }
    if (selectedTileId) {
      setHover(null);
      window.requestAnimationFrame(positionPopover);
    }
  }, [selectedTileId, positionPopover]);

  /* ---------------- selection: pin style ---------------- */

  useEffect(() => {
    for (const p of pinsRef.current) {
      if (p.kind !== 'site') continue;
      const isSelected = p.id === selectedSiteId;
      p.el.classList.toggle('is-selected', isSelected);
      p.el.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
    }
  }, [selectedSiteId, ready]);

  /* ---------------- Escape closes the tile readout ---------------- */

  useEffect(() => {
    if (!selectedTileId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSelectedTileId(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [selectedTileId]);

  /* ---------------- imperative API for other sections ---------------- */

  useEffect(() => {
    registerMapApi({
      focusSite: (siteId: string) => {
        const map = mapRef.current;
        if (!map || !ready) {
          pendingPinFocusRef.current = siteId;
          return;
        }
        const site = sitesRef.current.find((s) => s.id === siteId);
        if (!site) return;
        const reduced = reducedRef.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        map.easeTo({
          center: [site.coordinates.lon, site.coordinates.lat],
          zoom: Math.max(map.getZoom(), 16.2),
          duration: reduced ? 0 : 650,
          essential: true,
        });
      },
      fitAoi: () => {
        fitToFrame(frameRef.current.bounds, true);
      },
    });
    return () => registerMapApi(null);
  }, [ready, registerMapApi, fitToFrame]);

  /* ---------------- control handlers ---------------- */

  const zoomBy = (direction: 1 | -1) => {
    const map = mapRef.current;
    if (!map) return;
    const reduced = reducedRef.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const opts = { duration: reduced ? 0 : 220 };
    if (direction > 0) map.zoomIn(opts);
    else map.zoomOut(opts);
  };

  const fitAoi = () => {
    fitToFrame(frame.bounds, true);
  };

  const chipForBand = (label: string): string => {
    const band = bands.find((x) => x.label === label);
    return band ? bandColor(band, bands) : 'var(--marigold)';
  };

  const helpId = 'map-help';

  return (
    <div className="plate-map" id="map-plate">
      <div className="plate-toolbar">
        <div className="layer-switch" role="group" aria-label="Map layer">
          {LAYERS.map((l) => (
            <button
              key={l.key}
              type="button"
              className="layer-btn"
              aria-pressed={layer === l.key}
              onClick={() => setLayer(l.key)}
            >
              {l.label}
            </button>
          ))}
        </div>
        <div className="map-tools" role="group" aria-label="Map zoom and framing">
          <button type="button" className="tool-btn tool-btn--glyph" aria-label="Zoom out" onClick={() => zoomBy(-1)} disabled={!ready}>
            <span aria-hidden="true">−</span>
          </button>
          <button type="button" className="tool-btn tool-btn--glyph" aria-label="Zoom in" onClick={() => zoomBy(1)} disabled={!ready}>
            <span aria-hidden="true">+</span>
          </button>
          <button type="button" className="tool-btn" onClick={fitAoi} disabled={!ready}>
            Fit AOI
          </button>
        </div>
      </div>

      {basemapFailed && (
        <p className="map-notice" role="status">
          Basemap tiles are unavailable right now. The heat layers, pins and controls still work on a plain background.
        </p>
      )}

      {uniformNotice && (
        <p className="map-notice map-notice--info" role="note">
          {uniformNotice}
        </p>
      )}

      <div className="map-canvas-wrap" ref={wrapRef}>
        <div
          ref={hostRef}
          id="heat-map-canvas"
          className="map-canvas"
          role="region"
          aria-label={`Interactive heat map of ${aoi.name}, ${aoi.place}, for ${studyDateLong}`}
          aria-describedby={helpId}
        />
        <p id={helpId} className="sr-only">
          Drag to pan the map, or use the Zoom in, Zoom out and Fit AOI buttons. Pinch to zoom on a touch screen. Hover over
          or tap a tile to read its Snapshot temperature, Exceedance hours, Heat Severity Score and Heat Zone. Select a
          Site pin to open that Site&apos;s column in the comparison below. The tile data table under the map lists the same
          readings for every tile.
        </p>

        {!ready && !mapFailed && <div className="map-loading">Loading the map…</div>}

        {mapFailed && (
          <div className="map-fallback">
            <p>
              The interactive map could not start in this browser. The tile data table below lists every tile reading, and
              the Site comparison covers every Site.
            </p>
          </div>
        )}

        {hover && hoverTile && !selectedTile && (
          <div
            className="map-hover"
            aria-hidden="true"
            style={{
              left: `clamp(96px, ${Math.round(hover.x)}px, calc(100% - 96px))`,
              top: Math.round(hover.y),
            }}
          >
            <strong>{num(hoverTile.snapshot_temp_c, 1)} °C</strong>
            <span>Score {score(hoverTile.severity_score)}</span>
          </div>
        )}

        {selectedTile && (
          <div className="tile-pop" ref={popoverRef} role="group" aria-label={`Tile ${selectedTile.id} readings`}>
            <div className="tile-pop__head">
              <span className="tile-pop__id">Tile {selectedTile.id}</span>
              <button
                type="button"
                className="tile-pop__close"
                aria-label="Close tile readings"
                onClick={() => setSelectedTileId(null)}
              >
                <span aria-hidden="true">×</span>
              </button>
            </div>
            <p className="tile-pop__where">{latLon(selectedTile.centroid.lat, selectedTile.centroid.lon)}</p>
            <div className="tile-pop__temp">
              <span className="tile-pop__temp-num">{num(selectedTile.snapshot_temp_c, 1)} °C</span>
              <span className="tile-pop__temp-f">{num(cToF(selectedTile.snapshot_temp_c), 1)} °F</span>
              <span className="tile-pop__temp-cap">Snapshot</span>
            </div>
            <dl className="tile-pop__rows">
              <dt>Exceedance</dt>
              <dd>{hours(selectedTile.exceedance_hours)}</dd>
              <dt>Heat Severity Score</dt>
              <dd>
                {score(selectedTile.severity_score)}
                <span className="band-chip band-chip--site">
                  <span className="band-swatch" style={{ ['--chip' as string]: chipForBand(selectedTile.severity_band) }} />
                  {selectedTile.severity_band}
                </span>
              </dd>
              <dt>Heat Zone</dt>
              <dd>
                <span
                  className="zone-swatch"
                  style={{ background: zoneColor(selectedTile.zone_label, zones.findIndex((z) => z.id === selectedTile.zone_id)) }}
                />
                {selectedTile.zone_label}
              </dd>
            </dl>
          </div>
        )}

        <div className="sr-only" aria-live="polite">
          {selectedTile
            ? `Tile ${selectedTile.id} at ${latLon(selectedTile.centroid.lat, selectedTile.centroid.lon)}. Snapshot temperature ${num(
                selectedTile.snapshot_temp_c,
                1,
              )} degrees Celsius, ${num(cToF(selectedTile.snapshot_temp_c), 1)} degrees Fahrenheit. Exceedance ${num(
                selectedTile.exceedance_hours,
                1,
              )} hours. Heat Severity Score ${score(selectedTile.severity_score)}, ${selectedTile.severity_band}. Heat Zone ${
                selectedTile.zone_label
              }.`
            : ''}
        </div>
      </div>

      <div className="legend-strip">
        <div className="legend-main">
          {layer === 'severity' && <SeverityLegend bands={bands} />}
          {layer === 'temperature' && (
            <TemperatureLegend
              min={domains.tempMin}
              max={domains.tempMax}
              uniform={domains.tempUniform}
              snapshotTimeLocal={snapshotTimeLocal}
              timezoneLabel={timezoneLabel}
              studyDateLabel={studyDateLabel}
            />
          )}
          {layer === 'exceedance' && (
            <ExceedanceLegend
              min={domains.exceedMin}
              max={domains.exceedMax}
              uniform={domains.exceedUniform}
              thresholdC={thresholdC}
              direction={exceedanceDirection}
              studyDateLabel={studyDateLabel}
            />
          )}
          {layer === 'zones' && <ZoneLegend zones={zones} />}
        </div>
        <div className="legend-key">
          <p className="key-title">Map key</p>
          <ul className="map-key">
            {sites.map((s) => (
              <li key={s.id}>
                <PinBadge kind={s.role} />
                <span>{shortSiteName(s.name)}</span>
              </li>
            ))}
            {referencePoints.map((rp) => (
              <li key={rp.id}>
                <PinBadge kind="reference" />
                <span>
                  <strong>{rp.name}</strong>
                  <span className="key-ref-note">Reference Point: context only, not a measured Site</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <details
        className="tile-table"
        onToggle={(e) => {
          if (e.currentTarget.open) setTableOpen(true);
        }}
      >
        <summary>
          Tile data table ({plural(tiles.length, 'tile')}, {studyDateLabel})
        </summary>
        {tableOpen && (
          <div className="tile-table__body">
            <p className="tile-table__help">
              Every tile on the map for {studyDateLong}, hottest first. This table is the text equivalent of the map for
              keyboard and screen-reader use. The {plural(tiles.length, 'tile')} are listed in pages of {TILE_PAGE_SIZE};
              the selected page is shown with its readings.
            </p>
            <div className="table-scroll" ref={tableScrollerRef} tabIndex={0} role="region" aria-label="Tile data table, scroll to see all columns">
              <table className="data-table tile-data-table">
                <caption className="sr-only">
                  Tile readings on {studyDateLong}, hottest first (tiles {fmtInt(tilePageStart + 1)} to {fmtInt(tilePageEnd)} of{' '}
                  {fmtInt(tiles.length)}): centroid, Snapshot temperature, Exceedance hours, Heat Severity Score and band, and
                  Heat Zone.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Tile</th>
                    <th scope="col">Centroid</th>
                    <th scope="col" className="num">
                      Snapshot temperature
                    </th>
                    <th scope="col" className="num">
                      Exceedance
                    </th>
                    <th scope="col" className="num">
                      Heat Severity Score
                    </th>
                    <th scope="col">Band</th>
                    <th scope="col">Heat Zone</th>
                  </tr>
                </thead>
                <tbody>
                  {tilePageRows.map((t) => (
                    <tr key={t.id}>
                      <th scope="row" className="mono">
                        {t.id}
                      </th>
                      <td className="tile-centroid">{latLon(t.centroid.lat, t.centroid.lon)}</td>
                      <td className="num">
                        {num(t.snapshot_temp_c, 1)} °C
                        <span className="cell-sub">{num(cToF(t.snapshot_temp_c), 1)} °F</span>
                      </td>
                      <td className="num">{hours(t.exceedance_hours)}</td>
                      <td className="num">{score(t.severity_score)}</td>
                      <td>{t.severity_band}</td>
                      <td>{t.zone_label}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="tile-table__pager">
              <p className="tile-table__range" role="status">
                Showing tiles <strong>{fmtInt(tilePageStart + 1)}–{fmtInt(tilePageEnd)}</strong> of {fmtInt(tiles.length)}, hottest first
              </p>
              {tilePageCount > 1 && (
                <div className="tile-table__pager-btns" role="group" aria-label="Tile data table pages">
                  <button
                    type="button"
                    className="btn btn--ghost"
                    aria-label="Previous page of tiles"
                    onClick={() => goToTilePage(tilePage - 1)}
                    disabled={tilePage === 0}
                  >
                    Previous
                  </button>
                  <span className="tile-table__page">
                    Page {tilePage + 1} of {tilePageCount}
                  </span>
                  <button
                    type="button"
                    className="btn btn--ghost"
                    aria-label="Next page of tiles"
                    onClick={() => goToTilePage(tilePage + 1)}
                    disabled={tilePage === tilePageCount - 1}
                  >
                    Next
                  </button>
                </div>
              )}
            </div>
          </div>
        )}
      </details>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Legends                                                             */
/* ------------------------------------------------------------------ */

function SeverityLegend({ bands }: { bands: MethodologyBand[] }) {
  const max = bands.reduce((m, b) => Math.max(m, b.max), 0) || 100;
  const ticks = linearTicks(0, max, 5);
  return (
    <>
      <div className="legend-title">
        Heat Severity Score <span className="legend-note">0–100, relative within this AOI and Study Date</span>
      </div>
      <div
        className="ramp"
        role="img"
        aria-label={`Color ramp from pale straw at a score of 0 to dusk aubergine at a score of ${max}`}
      />
      <ul className="ramp-ticks ramp-ticks--single" aria-label="Heat Severity Score scale">
        {ticks.map((v, i) => (
          <li key={v} style={{ left: `${(i / (ticks.length - 1)) * 100}%` }}>
            {num(v, 0)}
          </li>
        ))}
      </ul>
      <div className="ramp-bands">
        {bands.map((b, i) => (
          <div className="band-item" key={b.label}>
            <span className="band-chip">
              <span className="band-swatch" style={{ ['--chip' as string]: bandColor(b, bands) }} />
              {b.label}
            </span>
            <span className="band-range">{bandRange(b, i === bands.length - 1)}</span>
          </div>
        ))}
      </div>
      <p className="legend-foot">
        Lower scores are cooler and less persistent within this AOI. Read every score as relative exposure, not risk.
      </p>
    </>
  );
}

function TemperatureLegend({
  min,
  max,
  uniform,
  snapshotTimeLocal,
  timezoneLabel,
  studyDateLabel,
}: {
  min: number;
  max: number;
  uniform: boolean;
  snapshotTimeLocal: string;
  timezoneLabel: string;
  studyDateLabel: string;
}) {
  const ticks = linearTicks(min, max, 5);
  return (
    <>
      <div className="legend-title">
        Snapshot temperature{' '}
        <span className="legend-note">
          {snapshotTimeLocal} {timezoneLabel}, {studyDateLabel}. °C first, °F below.
        </span>
      </div>
      {uniform ? (
        <>
          <div
            className="ramp ramp--solid"
            style={{ background: temperatureUniformColor(min) }}
            role="img"
            aria-label={`Every tile returned ${num(min, 2)} degrees Celsius (${num(cToF(min), 2)} degrees Fahrenheit)`}
          />
          <p className="legend-value">
            {num(min, 2)} °C <span className="tick-f">({num(cToF(min), 2)} °F)</span> on every tile
          </p>
          <p className="legend-foot">
            Every tile returned the same Snapshot temperature, so one colour covers the AOI. There is no tile-to-tile
            difference to show on this layer.
          </p>
        </>
      ) : (
        <>
          <div
            className="ramp"
            role="img"
            aria-label={`Color ramp from ${num(min, 1)} degrees Celsius at the coolest tile to ${num(max, 1)} degrees Celsius at the hottest tile`}
          />
          <ul className="ramp-ticks" aria-label="Snapshot temperature scale in Celsius with Fahrenheit below">
            {ticks.map((t, i) => (
              <li key={i} style={{ left: `${(i / (ticks.length - 1)) * 100}%` }}>
                <span>{num(t, 1)} °C</span>
                <span className="tick-f">{num(cToF(t), 1)} °F</span>
              </li>
            ))}
          </ul>
          <p className="legend-foot">
            One reading per tile at the Snapshot hour. The ramp spans only this Study Date&apos;s tile range, from the
            coolest tile on the left to the hottest on the right, so a small numerical spread fills the full colours.
          </p>
        </>
      )}
    </>
  );
}

function ExceedanceLegend({
  min,
  max,
  uniform,
  thresholdC,
  direction,
  studyDateLabel,
}: {
  min: number;
  max: number;
  uniform: boolean;
  thresholdC: number;
  direction: string;
  studyDateLabel: string;
}) {
  const ticks = linearTicks(min, max, 5);
  return (
    <>
      <div className="legend-title">
        Exceedance hours{' '}
        <span className="legend-note">
          Hours strictly {direction} {num(thresholdC, 0)} °C ({num(cToF(thresholdC), 1)} °F) on {studyDateLabel}
        </span>
      </div>
      {uniform ? (
        <>
          <div
            className="ramp ramp--solid"
            style={{ background: exceedanceUniformColor(min) }}
            role="img"
            aria-label={`Every tile returned ${num(min, 1)} Exceedance hours`}
          />
          <p className="legend-value">{hours(min, 1)} on every tile</p>
          <p className="legend-foot">
            Every tile counts the same Exceedance hours above the threshold, so one colour covers the AOI. There is no
            tile-to-tile difference to show on this layer.
          </p>
        </>
      ) : (
        <>
          <div
            className="ramp"
            role="img"
            aria-label={`Color ramp from ${num(min, 1)} hours at the left to ${num(max, 1)} hours at the right`}
          />
          <ul className="ramp-ticks ramp-ticks--single" aria-label="Exceedance hours scale">
            {ticks.map((t, i) => (
              <li key={i} style={{ left: `${(i / (ticks.length - 1)) * 100}%` }}>
                {num(t, 1)} h
              </li>
            ))}
          </ul>
          <p className="legend-foot">
            Each tile counts the hours on the Study Date when its temperature was strictly {direction} the threshold. The
            ramp spans this date&apos;s tile range; lower counts are on the left.
          </p>
        </>
      )}
    </>
  );
}

function ZoneLegend({ zones }: { zones: Zone[] }) {
  const ordered = zonesInLegendOrder(zones);
  const populated = ordered.filter((z) => z.tile_count > 0);
  const empty = ordered.filter((z) => z.tile_count === 0);
  return (
    <>
      <div className="legend-title">
        Heat Zones <span className="legend-note">Groups of tiles with similar Snapshot temperature and Exceedance</span>
      </div>
      <ul className="zone-legend">
        {ordered.map((z) => (
          <li key={z.id} className={z.tile_count === 0 ? 'is-empty' : undefined}>
            <span className="zone-swatch" style={{ background: zoneColor(z.label, zones.findIndex((x) => x.id === z.id)) }} />
            <span className="zone-name">{z.label}</span>
            <span className="zone-count">{z.tile_count === 0 ? 'No tiles' : plural(z.tile_count, 'tile')}</span>
          </li>
        ))}
      </ul>
      <p className="legend-foot">
        {populated.length === 1 && empty.length > 0
          ? `All ${plural(populated[0].tile_count, 'tile')} fall in ${populated[0].label}: the heatmap returned one heat class across the AOI, so the other zones have no tiles.`
          : "Hot and Cooler come from each group's centroid Snapshot temperature; Persistent and Brief from its centroid Exceedance hours."}
      </p>
    </>
  );
}
