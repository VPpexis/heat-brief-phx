/**
 * Types for the Heat Brief PHX bundle (docs/data-contract.md, schema_version 2.0).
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

/** One Study Date's pair of heatmap requests (Snapshot and Exceedance). */
export interface HeatmapProvenance {
  study_date: string;
  snapshot: ProvenanceStep;
  exceedance: ProvenanceStep;
}

export interface Provenance {
  /** One entry per Study Date, ascending. */
  heatmaps: HeatmapProvenance[];
  env_params: SiteProvenanceStep[];
  /** Only Sites with a completed satellite response. */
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
  /** Primary / latest Study Date. */
  study_date: string;
  /** Every Study Date in the bundle, ascending. */
  available_dates: string[];
  timezone: string;
  timezone_label: string;
  snapshot_time_local: string;
  exceedance_threshold_c: number;
  exceedance_direction: string;
  /** Credits spent on the requests in this bundle (new in v2). */
  credits_spent: number;
  /** Credits spent on the superseded v1 bundle, kept in the pipeline archive only. */
  prior_credits_spent?: number;
  /** credits_spent + prior_credits_spent, when provided. */
  total_credits_spent?: number;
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
 * and carry null summary statistics.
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

/**
 * One Study Date's scored heat field: every returned tile and the four Heat
 * Zone summaries. Scores, bands and zones are computed independently for this
 * date and are relative to its own tiles only.
 */
export interface Observation {
  study_date: string;
  /** Short year label, e.g. "2023". */
  label: string;
  tiles: Tile[];
  zones: Zone[];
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
  segments?: Record<string, number> | null;
  buckets: LandCoverBuckets;
}

/** A Site's tile readings on one Study Date. */
export interface SiteDateReading {
  tile_id: string;
  snapshot_temp_c: number;
  exceedance_hours: number;
  severity_score: number;
  severity_band: string;
  zone_id: number;
  zone_label: string;
}

export interface Site {
  id: string;
  name: string;
  role: string;
  role_label: string;
  address: string;
  coordinates: LatLon;
  /** Top-level tile metrics mirror the primary Study Date reading. */
  tile_id: string;
  severity_score: number;
  severity_band: string;
  zone_id: number;
  zone_label: string;
  snapshot_temp_c: number;
  exceedance_hours: number;
  env: EnvParams;
  /** Null when the satellite request failed or returned unusable data. */
  land_cover: LandCover | null;
  /** Readings keyed by Study Date ISO; every Study Date in the bundle is present. */
  by_date: Record<string, SiteDateReading>;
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
  /** Every Study Date in the bundle, ascending; the primary date is last. */
  observations: Observation[];
  /** Primary (latest Study Date) mirrors, identical to the last observation. */
  tiles: Tile[];
  zones: Zone[];
  sites: Site[];
  reference_points: ReferencePoint[];
  heat_intelligence: HeatIntelligence;
  methodology: Methodology;
}

/** UI-facing description of one selectable Study Date. */
export interface StudyDateOption {
  iso: string;
  label: string;
  primary: boolean;
}
