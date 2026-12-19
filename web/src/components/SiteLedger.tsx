'use client';

import type { MethodologyBand, ReferencePoint, Site, StudyDateOption, Zone } from '@/lib/types';
import { LAND_COVER_BUCKETS, bandColor, zoneColor } from '@/lib/scales';
import { siteCoverage } from '@/lib/findings';
import { cToF, fmtDate, fmtInt, hours, latLon, meters, num, parseIsoDate, percent, score, shortSiteName, temp, wm2 } from '@/lib/format';
import { useHeatBriefUi } from './HeatBriefUi';
import { SatelliteImage } from './SatelliteImage';
import { PinBadge } from './PinBadge';

export interface SiteLedgerProps {
  sites: Site[];
  referencePoints: ReferencePoint[];
  bands: MethodologyBand[];
  thresholdC: number;
  exceedanceDirection: string;
  snapshotTimeLocal: string;
  /** Every Study Date in the bundle, ascending. */
  dates: StudyDateOption[];
}

function zoneSwatchColor(zones: Zone[], label: string): string {
  const idx = zones.findIndex((z) => z.label === label);
  return zoneColor(label, idx === -1 ? 0 : idx);
}

function TempValue({ celsius, digits = 1 }: { celsius: number; digits?: number }) {
  const t = temp(celsius, digits);
  return (
    <>
      <span>{t.c}</span>
      <span className="val-sub">{t.f}</span>
    </>
  );
}

/**
 * The same Site tile's readings on every Study Date in the bundle. Compact
 * table so the three years connect without competing with the primary
 * (2025-09-20) column above.
 */
function SiteYearsTable({ site, dates }: { site: Site; dates: StudyDateOption[] }) {
  const primaryLabel = dates.find((d) => d.primary)?.label ?? dates[dates.length - 1]?.label ?? '';
  return (
    <div className="site-years">
      <h4 className="site-years__title">Heat readings by Study Date</h4>
      <table className="site-years__table">
        <caption className="sr-only">
          Heat readings for {site.name} by Study Date. Each date is scored on its own tiles. {primaryLabel} is the primary
          Study Date used for the readings above.
        </caption>
        <thead>
          <tr>
            <th scope="col">Date</th>
            <th scope="col" className="num">
              Score
            </th>
            <th scope="col" className="num">
              Snapshot
            </th>
            <th scope="col" className="num">
              Exceedance
            </th>
          </tr>
        </thead>
        <tbody>
          {dates.map((d) => {
            const r = site.by_date[d.iso];
            if (!r) return null;
            return (
              <tr key={d.iso} className={d.primary ? 'is-primary' : undefined}>
                <th scope="row">
                  {d.label}
                  {d.primary && <span className="cell-sub">Primary</span>}
                </th>
                <td className="num">
                  {score(r.severity_score)}
                  <span className="cell-sub">{r.severity_band}</span>
                </td>
                <td className="num">{num(r.snapshot_temp_c, 1)} °C</td>
                <td className="num">{hours(r.exceedance_hours)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="site-years__note">Scores and bands are computed for each date separately; read them as relative within each year.</p>
    </div>
  );
}

export function SiteLedger({
  sites,
  referencePoints,
  bands,
  thresholdC,
  exceedanceDirection,
  snapshotTimeLocal,
  dates,
}: SiteLedgerProps) {
  // Site readings, environmental parameters and land cover belong to the primary
  // Study Date, so they stay put when the Study Date selector changes.
  const { selectedSiteId, showSiteOnMap, primaryObservation } = useHeatBriefUi();
  const tiles = primaryObservation.tiles;
  const zones = primaryObservation.zones;
  const studyDateIso = primaryObservation.study_date;
  const thresholdF = cToF(thresholdC);
  const measured = sites.filter((s) => s.land_cover);
  const unmeasured = sites.filter((s) => !s.land_cover);

  return (
    <>
      <div className="sites-sheet">
        <div className="sites-cols">
          {sites.map((site) => {
            const env = site.env;
            const apparent = temp(env.apparent_temperature_c, 1);
            const band = bands.find((b) => b.label === site.severity_band);
            const elev = meters(env.elevation_m);
            const isSelected = selectedSiteId === site.id;
            const titleId = `site-name-${site.id}`;
            const coverage = siteCoverage(site, tiles, studyDateIso);
            return (
              <article
                key={site.id}
                id={`site-${site.id}`}
                tabIndex={-1}
                className={isSelected ? 'site-col is-selected' : 'site-col'}
                aria-labelledby={titleId}
              >
                <header className="site-head">
                  <p className="site-role">
                    <PinBadge kind={site.role} size={18} />
                    <span>{site.role_label}</span>
                  </p>
                  <h3 className="site-name" id={titleId}>
                    {site.name}
                  </h3>
                  <p className="site-address">{site.address}</p>
                  {!coverage.inside && (
                    <p className="site-coverage-note">
                      <strong>Outside tile coverage.</strong> This Site is not inside any returned tile, so its heat readings
                      come from the nearest tile centroid
                      {coverage.assignedTileId ? ` (tile ${coverage.assignedTileId})` : ''}, about {fmtInt(coverage.distanceM)} m
                      away.
                    </p>
                  )}
                  <span className="site-selected-note">Selected on the map</span>
                  <button
                    type="button"
                    className="btn btn--ghost"
                    onClick={() => showSiteOnMap(site.id)}
                    aria-label={`Show ${shortSiteName(site.name)} on the map`}
                  >
                    Show on map
                  </button>
                </header>

                <dl className="site-metrics">
                  <div className="metric metric--lead">
                    <dt>
                      Apparent temperature <span className="metric-note">Lead comfort reading</span>
                    </dt>
                    <dd>
                      <span className="lead-temp">
                        <span className="lead-num">{num(env.apparent_temperature_c, 1)}</span>
                        <span className="lead-unit">°C</span>
                      </span>
                      <span className="lead-temp-f">{apparent.f}</span>
                      <span className="lead-note">Feels-like temperature at the Site&apos;s tile. It combines heat and humidity.</span>
                    </dd>
                  </div>

                  <div className="metric">
                    <dt>Heat Severity Score</dt>
                    <dd>
                      <span className="metric-strong">{score(site.severity_score)}</span>
                      <span className="band-chip band-chip--site">
                        <span
                          className="band-swatch"
                          style={{ ['--chip' as string]: band ? bandColor(band, bands) : 'var(--marigold)' }}
                        />
                        {site.severity_band}
                      </span>
                      <span className="zone-inline">
                        <span
                          className="zone-swatch"
                          style={{ background: zoneSwatchColor(zones, site.zone_label) }}
                          aria-hidden="true"
                        />
                        {site.zone_label}
                      </span>
                    </dd>
                  </div>

                  <div className="metric">
                    <dt>
                      Snapshot temperature <span className="metric-note">From the Site&apos;s tile at {snapshotTimeLocal}</span>
                    </dt>
                    <dd>
                      <TempValue celsius={site.snapshot_temp_c} />
                    </dd>
                  </div>

                  <div className="metric">
                    <dt>
                      Exceedance{' '}
                      <span className="metric-note">
                        Hours strictly {exceedanceDirection} {num(thresholdC, 0)} °C ({num(thresholdF, 0)} °F)
                      </span>
                    </dt>
                    <dd>{hours(site.exceedance_hours)}</dd>
                  </div>

                  <div className="metric">
                    <dt>Wet-bulb temperature</dt>
                    <dd>
                      <TempValue celsius={env.wet_bulb_temperature_c} />
                    </dd>
                  </div>

                  <div className="metric">
                    <dt>Relative humidity</dt>
                    <dd>{percent(env.relative_humidity_percent)}</dd>
                  </div>

                  <div className="metric">
                    <dt>
                      US AQI <span className="metric-note">Air quality index</span>
                    </dt>
                    <dd>{num(env.air_quality_idx, 1)}</dd>
                  </div>

                  <div className="metric">
                    <dt>
                      Clear-sky solar irradiance <span className="metric-note">GHI</span>
                    </dt>
                    <dd>{wm2(env.solar_irradiance_ghi_w_m2)}</dd>
                  </div>

                  <div className="metric">
                    <dt>Elevation</dt>
                    <dd>
                      <span>{elev.m}</span>
                      <span className="val-sub">{elev.ft}</span>
                    </dd>
                  </div>

                  <div className="metric">
                    <dt>
                      Anchor temperature{' '}
                      <span className="metric-note">Tile Snapshot value used for this Site&apos;s environmental request</span>
                    </dt>
                    <dd>
                      <TempValue celsius={env.anchor_temperature_c} />
                    </dd>
                  </div>
                </dl>

                <SiteYearsTable site={site} dates={dates} />
              </article>
            );
          })}
        </div>

        <div className="landcover">
          <div className="lc-head">
            <h3>Land cover at the Sites</h3>
            <p>
              Satellite land cover is available for{' '}
              {measured.length === sites.length ? 'every Site' : `${measured.length} of ${sites.length} Sites`}. It describes
              what covers the ground near each Site, not temperature. Imagery year and date come from the satellite request
              and are separate from the Study Date heat readings.
            </p>
          </div>
          <div className="lc-grid">
            {sites.map((site) =>
              site.land_cover ? (
                <LandCoverColumn key={site.id} site={site} studyDateIso={studyDateIso} />
              ) : (
                <UnmeasuredColumn key={site.id} site={site} />
              ),
            )}
          </div>
        </div>
      </div>

      {referencePoints.map((rp) => (
        <p className="ref-note" key={rp.id}>
          <PinBadge kind="reference" size={22} />
          <span>
            <strong>
              Reference Point: {rp.name}
            </strong>{' '}
            ({latLon(rp.coordinates.lat, rp.coordinates.lon)}). {rp.note} It has no readings in this brief.
          </span>
        </p>
      ))}
    </>
  );
}

function LandCoverColumn({ site, studyDateIso }: { site: Site; studyDateIso: string }) {
  const lc = site.land_cover;
  if (!lc) return null;
  const shortName = shortSiteName(site.name);
  const buckets = lc.buckets;
  const bucketSentence = LAND_COVER_BUCKETS.map((b) => `${b.label} ${percent(Number(buckets[b.key]) || 0)}`).join(', ');
  const barLabel = `Land cover at ${shortName}: ${bucketSentence}.`;

  const segments = Object.entries(lc.segments ?? {})
    .map(([name, value]) => [name, Number(value) || 0] as const)
    .sort((a, b) => b[1] - a[1]);

  const year =
    lc.image_year === null || lc.image_year === undefined || String(lc.image_year).trim() === ''
      ? null
      : String(lc.image_year).trim();
  const studyYear = parseIsoDate(studyDateIso)?.getUTCFullYear() ?? null;
  const imageDate = lc.image_date ? String(lc.image_date) : null;
  const sameDate = !!imageDate && imageDate.slice(0, 10) === studyDateIso;

  let caption: string;
  if (!year && !imageDate) {
    // The satellite response did not date the image: say so plainly and do not imply Study Date imagery.
    caption = 'Image year and capture date were not provided, so this image is not dated to the Study Date.';
  } else {
    let dateNote: string;
    if (sameDate) dateNote = 'Captured on the Study Date.';
    else if (imageDate) dateNote = `Captured ${fmtDate(imageDate, 'long')}.`;
    else dateNote = 'Capture date unavailable.';
    const differsFromStudy =
      !sameDate && ((year !== null && studyYear !== null && Number(year) !== studyYear) || !!imageDate);
    caption = `${year ? `Image year ${year}.` : 'Image year unavailable.'} ${dateNote}${differsFromStudy ? ' Not a Study Date image.' : ''}`;
  }
  const alt = `Satellite image of ${site.name}`;

  return (
    <div className="lc-col">
      <h4 className="lc-site">{site.name}</h4>
      {lc.image_url ? (
        <SatelliteImage src={lc.image_url} alt={alt} />
      ) : (
        <div className="lc-thumb lc-thumb--empty" role="img" aria-label={`${alt}: image not available`}>
          <span>Image not available</span>
        </div>
      )}
      <p className="lc-caption">{caption}</p>
      <div className="lc-bar" role="img" aria-label={barLabel}>
        {LAND_COVER_BUCKETS.map((b) => {
          const value = Number(buckets[b.key]) || 0;
          return value > 0 ? <span key={b.key} style={{ width: `${value}%`, background: b.color }} /> : null;
        })}
      </div>
      <ul className="lc-legend" aria-label={`Land cover breakdown for ${shortName}`}>
        {LAND_COVER_BUCKETS.map((b) => (
          <li key={b.key}>
            <span className="zone-swatch" style={{ background: b.color }} aria-hidden="true" />
            <span className="lc-legend-name">{b.short}</span>
            <span className="lc-legend-val">{percent(Number(buckets[b.key]) || 0)}</span>
          </li>
        ))}
      </ul>
      {segments.length > 0 && (
        <details className="lc-raw">
          <summary>Raw satellite classes ({segments.length})</summary>
          <ul className="lc-raw__list">
            {segments.map(([name, value]) => (
              <li key={name}>
                <span>{name}</span>
                <span>{percent(value)}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function UnmeasuredColumn({ site }: { site: Site }) {
  return (
    <div className="lc-col lc-col--unmeasured">
      <h4 className="lc-site">{site.name}</h4>
      <p className="lc-empty">
        <strong>No satellite measurement.</strong> The satellite land-cover request for this Site did not return usable
        data for this brief, so there is no imagery, land-cover bar or class breakdown here. Its heat readings come from
        the tile that contains it.
      </p>
    </div>
  );
}
