import type { Aoi, LatLon, PolygonGeometry, ReferencePoint, Site, Tile } from './types';

export type Point = [number, number];

export interface CoverageGeometry {
  type: 'MultiPolygon';
  coordinates: number[][][][];
}

export interface CoverageFrame {
  geometry: CoverageGeometry;
  /** [[west, south], [east, north]] covering returned tiles and every marker. */
  bounds: [[number, number], [number, number]];
}

const roundKey = (p: Point) => `${p[0].toFixed(7)},${p[1].toFixed(7)}`;

interface EdgeRecord {
  a: Point;
  b: Point;
  count: number;
}

/**
 * Exact outer boundary of the returned tile grid: shared internal edges are
 * cancelled, and the remaining boundary edges are stitched into rings. The
 * map outline therefore sits on real tile edges instead of the requested AOI
 * rectangle, which can extend beyond the tiles the API returns.
 */
export function tileCoverageOutline(tiles: Tile[], fallback: PolygonGeometry): CoverageGeometry {
  const edges = new Map<string, EdgeRecord>();
  for (const tile of tiles) {
    const ring = tile.geometry.coordinates[0];
    if (!Array.isArray(ring) || ring.length < 4) continue;
    for (let i = 0; i < ring.length - 1; i++) {
      const a: Point = [ring[i][0], ring[i][1]];
      const b: Point = [ring[i + 1][0], ring[i + 1][1]];
      const ka = roundKey(a);
      const kb = roundKey(b);
      if (ka === kb) continue;
      const key = ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`;
      const existing = edges.get(key);
      if (existing) existing.count += 1;
      else edges.set(key, { a, b, count: 1 });
    }
  }

  const boundary = [...edges.values()].filter((e) => e.count === 1);
  if (boundary.length === 0) {
    return { type: 'MultiPolygon', coordinates: [fallback.coordinates] };
  }

  const adjacency = new Map<string, number[]>();
  boundary.forEach((e, i) => {
    for (const key of [roundKey(e.a), roundKey(e.b)]) {
      const list = adjacency.get(key) ?? [];
      list.push(i);
      adjacency.set(key, list);
    }
  });

  const used = new Set<number>();
  const loops: Point[][] = [];
  for (let start = 0; start < boundary.length; start++) {
    if (used.has(start)) continue;
    const first = boundary[start];
    used.add(start);
    const loop: Point[] = [first.a, first.b];
    let current = roundKey(first.b);
    const startKey = roundKey(first.a);
    let guard = 0;
    while (current !== startKey && guard < boundary.length * 2) {
      guard += 1;
      const nextIndex = (adjacency.get(current) ?? []).find((idx) => !used.has(idx));
      if (nextIndex == null) break;
      used.add(nextIndex);
      const edge = boundary[nextIndex];
      const next = roundKey(edge.a) === current ? edge.b : edge.a;
      loop.push(next);
      current = roundKey(next);
    }
    if (loop.length >= 4 && roundKey(loop[0]) === roundKey(loop[loop.length - 1])) {
      loops.push(loop);
    }
  }

  if (loops.length === 0) {
    return { type: 'MultiPolygon', coordinates: [fallback.coordinates] };
  }
  return { type: 'MultiPolygon', coordinates: loops.map((loop) => [loop]) };
}

export function coverageFrame(
  tiles: Tile[],
  aoi: Aoi,
  sites: Site[],
  referencePoints: ReferencePoint[],
): CoverageFrame {
  const geometry = tileCoverageOutline(tiles, aoi.polygon);
  let west = Infinity;
  let east = -Infinity;
  let south = Infinity;
  let north = -Infinity;

  const include = (lon: number, lat: number) => {
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
    if (lon < west) west = lon;
    if (lon > east) east = lon;
    if (lat < south) south = lat;
    if (lat > north) north = lat;
  };

  for (const polygon of geometry.coordinates) {
    for (const ring of polygon) {
      for (const point of ring) include(point[0], point[1]);
    }
  }
  const markers: Array<LatLon> = [
    ...sites.map((s) => s.coordinates),
    ...referencePoints.map((r) => r.coordinates),
  ];
  for (const m of markers) include(m.lon, m.lat);

  if (!Number.isFinite(west) || !Number.isFinite(east) || !Number.isFinite(south) || !Number.isFinite(north)) {
    const b = aoi.bounds;
    return { geometry, bounds: [[b.west, b.south], [b.east, b.north]] };
  }
  return { geometry, bounds: [[west, south], [east, north]] };
}
