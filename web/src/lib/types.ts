/**
 * Types for the Heat Brief PHX bundle (docs/data-contract.md, schema_version 1.0).
 * The bundle is read once at build time; nothing here is fetched at runtime.
 */

export interface LatLon {
  lat: number;
  lon: number;
}

export interface PolygonGeometry {
  type: 'Polygon';
  coordinates: number[][][];
}

export interface AoIBounds {
  west: number;
  east: number;
  south: number;
  north: number;
}

export interface Aoi {
  id: string;
  name: string;
  place: string;
  description: string;
  bounds: AoIBounds;
  center: LatLon;
  approximate_area_km2: number;
  polygon: PolygonGeometry;
}

export interface Citation {
  id: string;
  label: string;
  url: string;
}

export interface ProvenanceStep {
  activity_id: string;
  credits: number;
  fetched_at: string;
}

export interface SiteProvenanceStep extends ProvenanceStep {
  site_id: string;
}

export interface Provenance {
  heatmap_snapshot: ProvenanceStep;
  heatmap_exceedance: ProvenanceStep;
  env_params: SiteProvenanceStep[];
  satellite: SiteProvenanceStep[];
  heat_intelligence: ProvenanceStep;
}

export interface MetaLinks {
  json_brief: string;
  pdf_brief: string;
  heat_intelligence_report: string;
}

export interface Meta {
  product: string;
  schema_version: string;
  generated_at: string;
  methodology_version: string;
  study_date: string;
  timezone: string;
  timezone_label: string;
  snapshot_time_local: string;
  exceedance_threshold_c: number;
  exceedance_direction: string;
  credits_spent: number;
  aoi: Aoi;
  links: MetaLinks;
  provenance: Provenance;
  citations: Citation[];
  limitations: string[];
}

export interface Tile {
  id: string;
  centroid: LatLon;
  geometry: PolygonGeometry;
  snapshot_temp_c: number;
  exceedance_hours: number;
  severity_score: number;
  severity_band: string;
  zone_id: number;
  zone_label: string;
}

/**
 * A Heat Zone summary. Zones with no member tiles (which happens when the
 * heatmap resolves a single heat class across the AOI) keep `tile_count: 0`
 * and may carry null summary statistics.
 */
export interface Zone {
  id: number;
  label: string;
  tile_count: number;
  mean_severity_score: number | null;
  mean_snapshot_temp_c: number | null;
  mean_exceedance_hours: number | null;
  min_severity_score: number | null;
  max_severity_score: number | null;
}

export interface EnvParams {
  anchor_temperature_c: number;
  apparent_temperature_c: number;
  wet_bulb_temperature_c: number;
  relative_humidity_percent: number;
  air_quality_idx: number;
  solar_irradiance_ghi_w_m2: number;
  elevation_m: number;
  timezone?: string;
}

export interface LandCoverBuckets {
  impervious_pct: number;
  vegetation_pct: number;
  bare_pct: number;
  water_pct: number;
  other_pct: number;
}

export interface LandCover {
  image_url?: string | null;
  image_year?: number | string | null;
  image_date?: string | null;
  segments: Record<string, number>;
  buckets: LandCoverBuckets;
}

export interface Site {
  id: string;
  name: string;
  role: string;
  role_label: string;
  address: string;
  coordinates: LatLon;
  tile_id: string;
  severity_score: number;
  severity_band: string;
  zone_id: number;
  zone_label: string;
  snapshot_temp_c: number;
  exceedance_hours: number;
  env: EnvParams;
  land_cover: LandCover | null;
}

export interface ReferencePoint {
  id: string;
  name: string;
  coordinates: LatLon;
  note: string;
}

export interface HeatIntelligence {
  title: string;
  anchor_tile_id: string;
  anchor_coordinates: LatLon;
  anchor_snapshot_temp_f: number;
  analyses: string[];
  pdf_url: string;
  summary?: string | null;
}

export interface WhyAoiItem {
  title: string;
  body: string;
  citation_ids: string[];
}

export interface MethodologyBand {
  label: string;
  min: number;
  max: number;
}

export interface Methodology {
  score: string;
  bands: MethodologyBand[];
  zones: string;
  units: string;
  data_caveats: string[];
}

export interface HeatBriefBundle {
  meta: Meta;
  tiles: Tile[];
  zones: Zone[];
  sites: Site[];
  reference_points: ReferencePoint[];
  heat_intelligence: HeatIntelligence;
  context: {
    why_this_aoi: WhyAoiItem[];
  };
  methodology: Methodology;
}
