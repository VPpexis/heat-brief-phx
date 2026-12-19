'use client';

import type { Aoi, MethodologyBand, Site, Zone } from '@/lib/types';
import { isZonePopulated, linearTicks, zoneColor, zonesBySeverity } from '@/lib/scales';
import { fieldNotes } from '@/lib/findings';
import { cToF, fmtDate, fmtInt, hours, num, score } from '@/lib/format';
import { useHeatBriefUi } from './HeatBriefUi';
import { ZoneShowButton } from './ZoneShowButton';

export interface HeatZonesSectionProps {
  aoi: Aoi;
  sites: Site[];
  bands: MethodologyBand[];
}

function zoneColorForZone(zone: Zone, zones: Zone[]): string {
  const idx = zones.findIndex((z) => z.id === zone.id);
  return zoneColor(zone.label, idx === -1 ? 0 : idx);
}

/**
 * Heat Zones on the selected Study Date: mean-score chart, summary table and
 * computed notes. Everything here re-renders when the Study Date selector
 * changes; scores are relative to that date's own tiles.
 */
export function HeatZonesSection({ aoi, sites, bands }: HeatZonesSectionProps) {
  const { observation, studyDate, primaryDate } = useHeatBriefUi();
  const { tiles, zones } = observation;

  const notes = fieldNotes({ aoi, sites, tiles, zones, studyDate }).filter((n) => n.id === 'uniform' || n.id === 'zones');

  const zoneRows = zonesBySeverity(zones);
  const zoneTicks = linearTicks(0, bands[bands.length - 1]?.max ?? 100, 5);
  const zoneMax = zoneTicks[zoneTicks.length - 1] || 100;
  const zoneChartLabel = `Horizontal bar chart of mean Heat Severity Score on ${fmtDate(studyDate, 'long')}, on a 0 to ${zoneMax} scale: ${zoneRows
    .map((z) => (isZonePopulated(z) ? `${z.label} ${score(z.mean_severity_score as number)}` : `${z.label} no tiles`))
    .join('; ')}.`;
  const isPrimary = studyDate === primaryDate;

  return (
    <section className="section wrap" id="zones" aria-labelledby="zones-title">
      <div className="section-head">
        <h2 className="section-title" id="zones-title">
          Heat Zones
        </h2>
        <p className="section-lede">
          Heat Zones group tiles that share similar Snapshot temperature and Exceedance. The two warmer groups are Hot and
          the two cooler groups Cooler; within each pair, the group with more Exceedance hours is Persistent and the other
          is Brief. The same four colours appear in the Heat Zones layer on the map.
        </p>
        <p className="section-context">
          Showing <strong>{fmtDate(studyDate, 'long')}</strong>
          {isPrimary
            ? ', the primary Study Date. Zones and scores are relative to this date’s own tiles.'
            : '. Scores and zones are computed independently for this date and are not comparable with other dates.'}
        </p>
      </div>

      {notes.length > 0 && (
        <div className="data-note" role="note">
          {notes.map((n) => (
            <p key={n.id}>
              <strong>{n.title}.</strong> {n.body}
            </p>
          ))}
        </div>
      )}

      <div className="zones-layout">
        <figure className="zone-chart" aria-labelledby="zone-chart-title">
          <figcaption id="zone-chart-title">Mean Heat Severity Score by Heat Zone</figcaption>
          <div className="bars" role="img" aria-label={zoneChartLabel}>
            {zoneRows.map((z) => {
              const populated = isZonePopulated(z);
              const color = zoneColorForZone(z, zones);
              const value = populated ? Math.max(0, Math.min(zoneMax, z.mean_severity_score as number)) : 0;
              return (
                <div className={`bar-row${populated ? '' : ' bar-row--empty'}`} key={z.id}>
                  <span className="bar-label">
                    <span className="zone-swatch" style={{ background: color }} aria-hidden="true" />
                    {z.label}
                  </span>
                  {populated ? (
                    <>
                      <span className="bar-track">
                        <span className="bar-fill" style={{ width: `${(value / zoneMax) * 100}%`, background: color }} />
                      </span>
                      <span className="bar-val">{score(z.mean_severity_score as number)}</span>
                    </>
                  ) : (
                    <span className="bar-empty">No tiles in this zone</span>
                  )}
                </div>
              );
            })}
            <div className="bar-row bar-row--axis" aria-hidden="true">
              <span />
              <span className="bar-axis">
                {zoneTicks.map((t) => (
                  <span key={t}>{num(t, 0)}</span>
                ))}
              </span>
              <span />
            </div>
          </div>
          <p className="chart-note">
            Bars share a 0–{zoneMax} scale. Mean Heat Severity Score averages the tiles in each zone; scores are relative
            to this AOI and Study Date ({fmtDate(studyDate, 'short')}).
          </p>
          <ZoneShowButton />
        </figure>

        <div className="table-scroll" tabIndex={0} role="region" aria-label="Heat Zone summary table, scroll to see all columns">
          <table className="data-table zone-table">
            <caption className="sr-only">
              Heat Zone summary for {fmtDate(studyDate, 'long')}: tile count, mean Heat Severity Score, mean Snapshot
              temperature in Celsius and Fahrenheit, mean Exceedance hours, and score range for each Heat Zone. Zones
              without tiles on this date show no values.
            </caption>
            <thead>
              <tr>
                <th scope="col">Heat Zone</th>
                <th scope="col" className="num">
                  Tiles
                </th>
                <th scope="col" className="num">
                  Mean Heat Severity Score
                </th>
                <th scope="col" className="num">
                  Mean Snapshot temperature
                </th>
                <th scope="col" className="num">
                  Mean Exceedance
                </th>
                <th scope="col" className="num">
                  Score range
                </th>
              </tr>
            </thead>
            <tbody>
              {zoneRows.map((z) => {
                const populated = isZonePopulated(z);
                return (
                  <tr key={z.id} className={populated ? undefined : 'is-empty'}>
                    <th scope="row">
                      <span className="zone-inline">
                        <span
                          className="zone-swatch"
                          style={{ background: zoneColorForZone(z, zones) }}
                          aria-hidden="true"
                        />
                        {z.label}
                      </span>
                    </th>
                    <td className="num">{fmtInt(z.tile_count)}</td>
                    <td className="num">{populated ? score(z.mean_severity_score as number) : '—'}</td>
                    <td className="num">
                      {populated && z.mean_snapshot_temp_c !== null ? (
                        <>
                          <span className="cell-main">{num(z.mean_snapshot_temp_c, 1)} °C</span>
                          <span className="cell-sub">{num(cToF(z.mean_snapshot_temp_c), 1)} °F</span>
                        </>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="num">
                      {populated && z.mean_exceedance_hours !== null ? hours(z.mean_exceedance_hours) : '—'}
                    </td>
                    <td className="num">
                      {populated && z.min_severity_score !== null && z.max_severity_score !== null
                        ? `${score(z.min_severity_score)}–${score(z.max_severity_score)}`
                        : '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
