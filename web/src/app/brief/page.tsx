import type { Metadata } from 'next';
import Link from 'next/link';
import { loadBundle } from '@/lib/data';
import { briefFindings, primaryObservation, siteCoverage, summarizeObservation } from '@/lib/findings';
import { LAND_COVER_BUCKETS, bandColor, isZonePopulated, zoneColor, zonesBySeverity } from '@/lib/scales';
import {
  bandRange,
  cToF,
  fmtDate,
  fmtInt,
  fmtTimestampUtc,
  hours,
  km2,
  latLon,
  listSentence,
  listWords,
  num,
  percent,
  score,
  sentenceCase,
  shortSiteName,
  studyDatesLine,
  tempFromF,
  wm2,
} from '@/lib/format';
import { PrintButton } from '@/components/PrintButton';

export const metadata: Metadata = {
  title: 'Printable brief',
  description:
    'Two-page printable planner brief for Central Phoenix, Phoenix, Arizona across three Study Dates: key findings, Heat Zones, Site comparison, multi-year summary, method and provenance.',
};

function displayUrl(url: string): string {
  return url.replace(/^https?:\/\//, '').replace(/\/$/, '');
}

function rangeOrSingle(min: number, max: number, fmt: (v: number) => string): string {
  return Math.abs(max - min) < 0.0005 ? fmt(min) : `${fmt(min)}–${fmt(max)}`;
}

export default function BriefPage() {
  const bundle = loadBundle();
  const { meta, sites, reference_points: referencePoints, heat_intelligence: hi, methodology, observations } = bundle;
  const primaryObs = primaryObservation(bundle);
  const tiles = primaryObs.tiles;
  const zones = primaryObs.zones;
  const aoi = meta.aoi;
  const primaryDate = meta.study_date;
  const studyDateLong = fmtDate(primaryDate, 'long');
  const studyDateWeekday = fmtDate(primaryDate, 'weekday');
  const thresholdC = meta.exceedance_threshold_c;
  const thresholdF = cToF(thresholdC);
  const bandLabels = methodology.bands.map((b) => b.label);
  const datesLine = studyDatesLine(observations.map((o) => ({ iso: o.study_date, label: o.label })));
  const dateCount = observations.length;

  const findings = briefFindings(bundle);
  const zoneRows = zonesBySeverity(zones);
  const populatedZones = zoneRows.filter(isZonePopulated);
  const zoneMax = methodology.bands[methodology.bands.length - 1]?.max ?? 100;
  const yearSummaries = observations.map((o) => summarizeObservation(o, bandLabels));

  const anchorTile = tiles.find((t) => t.id === hi.anchor_tile_id) ?? null;
  const anchorTemp = tempFromF(hi.anchor_snapshot_temp_f, 1);
  const analyses = listSentence(hi.analyses.map((s, i) => (i === 0 ? sentenceCase(s) : s.trim().toLowerCase())));

  const prov = meta.provenance;
  const siteNameById = (id: string) => shortSiteName(sites.find((s) => s.id === id)?.name ?? id);
  const provRows = [
    ...prov.heatmaps.flatMap((h) => {
      const day = fmtDate(h.study_date, 'short');
      return [
        { label: `Snapshot heatmap, ${day}`, activityId: h.snapshot.activity_id, credits: h.snapshot.credits, fetchedAt: h.snapshot.fetched_at },
        { label: `Exceedance heatmap, ${day}`, activityId: h.exceedance.activity_id, credits: h.exceedance.credits, fetchedAt: h.exceedance.fetched_at },
      ];
    }),
    ...prov.env_params.map((p) => ({ label: `Environmental: ${siteNameById(p.site_id)}`, activityId: p.activity_id, credits: p.credits, fetchedAt: p.fetched_at })),
    ...prov.satellite.map((p) => ({ label: `Satellite: ${siteNameById(p.site_id)}`, activityId: p.activity_id, credits: p.credits, fetchedAt: p.fetched_at })),
    { label: 'Heat Intelligence Report', activityId: prov.heat_intelligence.activity_id, credits: prov.heat_intelligence.credits, fetchedAt: prov.heat_intelligence.fetched_at },
  ];
  const hasPrior = typeof meta.prior_credits_spent === 'number';
  const hasTotal = typeof meta.total_credits_spent === 'number';

  const outsideSites = sites.map((s) => ({ site: s, cov: siteCoverage(s, tiles, primaryDate) })).filter((x) => !x.cov.inside);
  const measuredSites = sites.filter((s) => s.land_cover);
  const unmeasuredSites = sites.filter((s) => !s.land_cover);
  const undatedImages = measuredSites.filter((s) => {
    const lc = s.land_cover;
    if (!lc) return false;
    const hasYear = lc.image_year !== null && lc.image_year !== undefined && String(lc.image_year).trim() !== '';
    return !hasYear && !lc.image_date;
  });
  const landCoverSentence =
    measuredSites.length === 0
      ? 'No satellite land-cover measurement is available for any Site in this bundle.'
      : `Land-cover percentages are model estimates from satellite imagery; ${
          undatedImages.length === measuredSites.length
            ? 'the satellite responses did not provide an image year or capture date.'
            : undatedImages.length === 0
              ? 'imagery year and date come from the satellite response.'
              : `image year and capture date were missing for ${listWords(undatedImages.map((s) => shortSiteName(s.name)))}.`
        }${
          unmeasuredSites.length > 0
            ? ` ${listWords(unmeasuredSites.map((s) => shortSiteName(s.name)))} ${unmeasuredSites.length === 1 ? 'has' : 'have'} no satellite land-cover measurement.`
            : ''
        }`;
  const zoneLabelFor = (label: string) => {
    const idx = zones.findIndex((z) => z.label === label);
    return zoneColor(label, idx === -1 ? 0 : idx);
  };

  // Summarise when the cached requests were fetched (UTC).
  const fetched = provRows
    .map((r) => new Date(r.fetchedAt))
    .filter((d) => !Number.isNaN(d.getTime()))
    .sort((a, b) => a.getTime() - b.getTime());
  let fetchNote = '';
  if (fetched.length > 0) {
    const first = fetched[0];
    const last = fetched[fetched.length - 1];
    const dayFmt = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
    const timeFmt = new Intl.DateTimeFormat('en-US', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'UTC' });
    fetchNote =
      dayFmt.format(first) === dayFmt.format(last)
        ? `All requests fetched ${dayFmt.format(first)}, ${timeFmt.format(first)}–${timeFmt.format(last)} UTC.`
        : `Fetched ${fmtTimestampUtc(provRows[0].fetchedAt)} to ${fmtTimestampUtc(provRows[provRows.length - 1].fetchedAt)}.`;
  }

  const hasCitations = meta.citations.length > 0;

  return (
    <div className="brief-screen">
      <div className="brief-toolbar no-print">
        <div className="wrap brief-toolbar__inner">
          <p className="brief-toolbar__title">Printable brief</p>
          <div className="brief-toolbar__actions">
            <Link className="link-btn" href="/">
              Back to the full brief
            </Link>
            <PrintButton />
          </div>
        </div>
      </div>

      {/* ---------------------------------------------------------- */}
      {/* Page 1: masthead, key findings, Heat Zones, Site readings  */}
      {/* ---------------------------------------------------------- */}
      <article className="brief-sheet" aria-labelledby="brief-title">
        <header className="brief-masthead">
          <div>
            <h1 className="brief-title" id="brief-title">
              Heat Brief PHX
            </h1>
            <p className="brief-aoi">
              {aoi.name}, {aoi.place}
            </p>
          </div>
          <dl className="brief-meta">
            <dt>Primary Study Date</dt>
            <dd>{studyDateWeekday}</dd>
            <dt>All Study Dates</dt>
            <dd>{datesLine}</dd>
            <dt>Snapshot</dt>
            <dd>
              {meta.snapshot_time_local} {meta.timezone_label}
            </dd>
            <dt>Exceedance threshold</dt>
            <dd>
              {sentenceCase(meta.exceedance_direction)} {num(thresholdC, 0)} °C ({num(thresholdF, 0)} °F)
            </dd>
            <dt>AOI</dt>
            <dd>
              {km2(aoi.approximate_area_km2)}, centred {latLon(aoi.center.lat, aoi.center.lon)}
            </dd>
          </dl>
        </header>

        <section className="brief-section" aria-labelledby="bf-findings">
          <h2 className="brief-h2" id="bf-findings">
            Key findings for the primary Study Date
          </h2>
          <ul className="brief-findings">
            {findings.map((f) => (
              <li key={f.id}>
                <strong>{f.lead}</strong> {f.text}
              </li>
            ))}
          </ul>
        </section>

        <section className="brief-section" aria-labelledby="bf-zones">
          <h2 className="brief-h2" id="bf-zones">
            Heat Zones on {studyDateLong}
          </h2>
          <table className="brief-table">
            <caption>Tile counts, tile averages and score range by Heat Zone. Zones with no tiles are listed without values.</caption>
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
                  Mean Snapshot temp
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
                const color = zoneLabelFor(z.label);
                const value = populated ? Math.max(0, Math.min(zoneMax, z.mean_severity_score as number)) : 0;
                return (
                  <tr key={z.id} className={populated ? undefined : 'is-empty'}>
                    <th scope="row">
                      <span className="brief-swatch" style={{ background: color }} />
                      {z.label}
                    </th>
                    <td className="num">{fmtInt(z.tile_count)}</td>
                    <td className="num">
                      {populated ? (
                        <>
                          <span className="brief-bar" aria-hidden="true">
                            <span style={{ width: `${(value / zoneMax) * 100}%`, background: color }} />
                          </span>{' '}
                          {score(z.mean_severity_score as number)}
                        </>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="num">
                      {populated && z.mean_snapshot_temp_c !== null
                        ? `${num(z.mean_snapshot_temp_c, 1)} °C (${num(cToF(z.mean_snapshot_temp_c), 1)} °F)`
                        : '—'}
                    </td>
                    <td className="num">{populated && z.mean_exceedance_hours !== null ? hours(z.mean_exceedance_hours) : '—'}</td>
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
          <p className="brief-note">
            <strong>How to read the zones.</strong> Heat Zones group tiles with similar Snapshot temperature and Exceedance:
            the two warmer groups are Hot, the two cooler groups Cooler; within each pair, more Exceedance hours is Persistent
            and fewer is Brief.{' '}
            {populatedZones.length === 1 && zoneRows.length > 1
              ? `Only ${populatedZones[0].label} contains tiles on this date, because every tile carries the same heat reading.`
              : ''}{' '}
            Bars share a 0–{zoneMax} scale. Heat Severity Score is relative to this AOI and Study Date only and measures
            exposure, not vulnerability or health risk.
          </p>
        </section>

        <section className="brief-section" aria-labelledby="bf-sites">
          <h2 className="brief-h2" id="bf-sites">
            How the {sites.length === 3 ? 'three' : ''} Sites compare on {studyDateLong}
          </h2>
          <table className="brief-table brief-site-table">
            <caption>
              Site readings on the primary Study Date. Temperatures show °C first with °F in parentheses. Apparent
              temperature is the lead comfort reading.
            </caption>
            <thead>
              <tr>
                <th scope="col">Reading</th>
                {sites.map((s) => (
                  <th scope="col" key={s.id}>
                    <span className="brief-role">{s.role_label}</span> {s.name}
                    <span className="cell-sub">{s.address}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Apparent temperature</th>
                {sites.map((s) => (
                  <td key={s.id}>
                    <strong>{num(s.env.apparent_temperature_c, 1)} °C</strong>{' '}
                    <span className="brief-sub">({num(cToF(s.env.apparent_temperature_c), 1)} °F)</span>
                  </td>
                ))}
              </tr>
              <tr>
                <th scope="row">Heat Severity Score</th>
                {sites.map((s) => (
                  <td key={s.id}>
                    {score(s.severity_score)} ({s.severity_band})
                    <span className="cell-sub">
                      <span className="brief-swatch" style={{ background: zoneLabelFor(s.zone_label) }} />
                      {s.zone_label}
                    </span>
                  </td>
                ))}
              </tr>
              <tr>
                <th scope="row">Score on each Study Date</th>
                {sites.map((s) => (
                  <td key={s.id}>
                    {observations.map((o) => {
                      const r = s.by_date[o.study_date];
                      if (!r) return null;
                      return (
                        <span className="brief-yearline" key={o.study_date}>
                          <span className="brief-year__label">{o.label}</span> {score(r.severity_score)}{' '}
                          <span className="brief-sub">({r.severity_band})</span>
                        </span>
                      );
                    })}
                  </td>
                ))}
              </tr>
              <tr>
                <th scope="row">Snapshot temperature</th>
                {sites.map((s) => (
                  <td key={s.id}>
                    {num(s.snapshot_temp_c, 1)} °C <span className="brief-sub">({num(cToF(s.snapshot_temp_c), 1)} °F)</span>
                  </td>
                ))}
              </tr>
              <tr>
                <th scope="row">Exceedance</th>
                {sites.map((s) => (
                  <td key={s.id}>{hours(s.exceedance_hours)}</td>
                ))}
              </tr>
              <tr>
                <th scope="row">Wet-bulb temperature</th>
                {sites.map((s) => (
                  <td key={s.id}>
                    {num(s.env.wet_bulb_temperature_c, 1)} °C{' '}
                    <span className="brief-sub">({num(cToF(s.env.wet_bulb_temperature_c), 1)} °F)</span>
                  </td>
                ))}
              </tr>
              <tr>
                <th scope="row">Relative humidity</th>
                {sites.map((s) => (
                  <td key={s.id}>{percent(s.env.relative_humidity_percent)}</td>
                ))}
              </tr>
              <tr>
                <th scope="row">US AQI</th>
                {sites.map((s) => (
                  <td key={s.id}>{num(s.env.air_quality_idx, 1)}</td>
                ))}
              </tr>
              <tr>
                <th scope="row">Clear-sky solar irradiance (GHI)</th>
                {sites.map((s) => (
                  <td key={s.id}>{wm2(s.env.solar_irradiance_ghi_w_m2)}</td>
                ))}
              </tr>
              <tr>
                <th scope="row">Elevation</th>
                {sites.map((s) => (
                  <td key={s.id}>
                    {fmtInt(Math.round(s.env.elevation_m))} m{' '}
                    <span className="brief-sub">({fmtInt(Math.round(s.env.elevation_m * 3.28084))} ft)</span>
                  </td>
                ))}
              </tr>
              <tr>
                <th scope="row">Land cover: impervious / vegetation / bare / water / other</th>
                {sites.map((s) =>
                  s.land_cover ? (
                    <td key={s.id}>
                      {LAND_COVER_BUCKETS.map((b) => percent(Number(s.land_cover?.buckets?.[b.key]) || 0)).join(' / ')}
                    </td>
                  ) : (
                    <td key={s.id}>No satellite measurement</td>
                  ),
                )}
              </tr>
            </tbody>
          </table>
          <p className="brief-note">
            Each Site&apos;s environmental request used its tile&apos;s Snapshot temperature on the primary Study Date,{' '}
            {studyDateLong}, as the anchor.{' '}
            {outsideSites
              .map(
                (x) =>
                  `${shortSiteName(x.site.name)} lies outside returned tile coverage, so its heat readings come from the nearest tile centroid${
                    x.cov.assignedTileId ? ` (tile ${x.cov.assignedTileId})` : ''
                  }, about ${fmtInt(x.cov.distanceM)} m away.`,
              )
              .join(' ')}{' '}
            {landCoverSentence}{' '}
            {referencePoints.length > 0
              ? `The Reference Point (${referencePoints[0].name}) appears in the interactive map for context only and is not a measured Site.`
              : ''}
          </p>
        </section>

        <section className="brief-section" aria-labelledby="bf-hi">
          <h2 className="brief-h2" id="bf-hi">
            Heat Intelligence Report
          </h2>
          <div className="brief-hi">
            <p className="brief-p">
              <strong>Narrative context only.</strong> FortyGuard&apos;s vendor report (PDF: {hi.pdf_url}) is anchored at
              Tile {hi.anchor_tile_id}
              {anchorTile
                ? `, the highest-scoring tile on the primary Study Date (Heat Severity Score ${score(anchorTile.severity_score)}, ${anchorTile.severity_band}, ${anchorTile.zone_label}),`
                : ''}{' '}
              at {latLon(hi.anchor_coordinates.lat, hi.anchor_coordinates.lon)}, Snapshot temperature {anchorTemp.c} (
              {anchorTemp.f}; converted from the report&apos;s {num(hi.anchor_snapshot_temp_f, 1)} °F), with analyses:{' '}
              {analyses.toLowerCase() || 'not listed'}. It is never an input to the Heat Severity Score, the bands or the Heat
              Zones.
            </p>
            {hi.summary && (
              <p className="brief-p">
                <strong>From the generated summary:</strong> {hi.summary}
              </p>
            )}
          </div>
        </section>

        <footer className="brief-footer">
          <span>
            Heat Brief PHX. Printable brief for {aoi.name}, {aoi.place}. Primary Study Date {studyDateLong}
            {dateCount > 1 ? `, with ${datesLine} compared.` : '.'}
          </span>
          <span>Page 1 of 2</span>
        </footer>
      </article>

      {/* ---------------------------------------------------------- */}
      {/* Page 2: Study Dates overview, method, provenance            */}
      {/* ---------------------------------------------------------- */}
      <article className="brief-sheet brief-sheet--continue brief-page-break" aria-labelledby="bf-dates">
        <section className="brief-section" aria-labelledby="bf-dates">
          <h2 className="brief-h2" id="bf-dates">
            {dateCount > 1 ? `${dateCount === 3 ? 'Three' : dateCount} Study Dates at a glance` : 'Study Date at a glance'}
          </h2>
          <table className="brief-table brief-years-table">
            <caption>
              Each Study Date is a 14:00 {meta.timezone_label} Snapshot. Ranges run from the lowest to the highest tile on
              that date. Exceedance counts hours strictly above {num(thresholdC, 0)} °C ({num(thresholdF, 0)} °F).
            </caption>
            <thead>
              <tr>
                <th scope="col">Study Date</th>
                <th scope="col" className="num">
                  Tiles
                </th>
                <th scope="col" className="num">
                  Heat Severity Score
                </th>
                <th scope="col" className="num">
                  Snapshot temperature
                </th>
                <th scope="col" className="num">
                  Exceedance
                </th>
                <th scope="col" className="num">
                  Heat Zones with tiles
                </th>
              </tr>
            </thead>
            <tbody>
              {yearSummaries.map((s) => {
                const primary = s.studyDate === primaryDate;
                const zoneSub =
                  s.populatedZones === s.zoneCount
                    ? 'all populated'
                    : s.populatedZones === 1
                      ? 'single heat class'
                      : `${s.zoneCount - s.populatedZones} empty`;
                return (
                  <tr key={s.studyDate}>
                    <th scope="row">
                      {s.label}
                      <span className="cell-sub">
                        {fmtDate(s.studyDate, 'short')}
                        {primary ? ' (primary)' : ''}
                      </span>
                    </th>
                    <td className="num">{fmtInt(s.tileCount)}</td>
                    <td className="num">
                      {rangeOrSingle(s.scoreMin, s.scoreMax, (v) => score(v))}
                      <span className="cell-sub">{s.bands.join(', ') || '—'}</span>
                    </td>
                    <td className="num">
                      {rangeOrSingle(s.tempMin, s.tempMax, (v) => `${num(v, 1)} °C`)}
                      <span className="cell-sub">
                        ({rangeOrSingle(s.tempMin, s.tempMax, (v) => `${num(cToF(v), 1)} °F`)})
                      </span>
                    </td>
                    <td className="num">
                      {rangeOrSingle(s.exceedMin, s.exceedMax, (v) => hours(v, 1))}
                      <span className="cell-sub">{s.uniformField ? 'same on every tile' : 'tile range'}</span>
                    </td>
                    <td className="num">
                      {s.populatedZones} of {s.zoneCount}
                      <span className="cell-sub">{zoneSub}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="brief-note">
            <strong>Read across years with care.</strong> Heat Severity Score, bands and Heat Zones are computed
            independently on each Study Date from that date&apos;s own tiles.{' '}
            {dateCount > 1
              ? 'A score on one date is not directly comparable with a score on another; compare where the heat fell and how the readings moved.'
              : ''}
          </p>
        </section>

        <section className="brief-section" aria-labelledby="bf-method">
          <h2 className="brief-h2" id="bf-method">
            Method, limitations and data caveats
          </h2>
          <div className="brief-callout">
            <strong>Read the score as relative.</strong> Heat Severity Score compares tiles within this AOI and one Study
            Date only; each date is scored separately against its own tiles. It measures heat exposure (Snapshot temperature
            and Exceedance) and never vulnerability, health risk or who lives on a tile.
          </div>
          <div className="brief-flow">
            <h3 className="brief-h3">Heat Severity Score</h3>
            <p className="brief-p">{methodology.score}</p>
            <p className="brief-p brief-bands-line">
              <strong>Heat Severity Bands:</strong>{' '}
              {methodology.bands.map((b, i) => (
                <span key={b.label}>
                  <span className="brief-swatch" style={{ background: bandColor(b, methodology.bands) }} />
                  <strong>{b.label}</strong> {bandRange(b, i === methodology.bands.length - 1)}
                  {i < methodology.bands.length - 1 ? '; ' : '.'}
                </span>
              ))}
            </p>
            <h3 className="brief-h3">Heat Zones</h3>
            <p className="brief-p">{methodology.zones}</p>
            <h3 className="brief-h3">Units</h3>
            <p className="brief-p">{methodology.units}</p>
          </div>
          <h3 className="brief-h3">Limitations</h3>
          <ul className="brief-list brief-cols-3">
            {meta.limitations.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
          <h3 className="brief-h3">Data caveats</h3>
          <ul className="brief-list brief-cols-3">
            {methodology.data_caveats.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
        </section>

        <section className="brief-section" aria-labelledby="bf-prov">
          <h2 className="brief-h2" id="bf-prov">
            {hasCitations ? 'Provenance and citations' : 'Provenance'}
          </h2>
          <p className="brief-p brief-p--prov">
            Requested once from the FortyGuard API and cached for this static brief:{' '}
            <strong>{fmtInt(meta.credits_spent)}</strong> credits across {provRows.length} requests. {fetchNote} No calls run
            when this brief is opened. Bundle generated {fmtTimestampUtc(meta.generated_at)}.
            {hasPrior ? (
              <>
                {' '}
                The superseded earlier release spent a further {fmtInt(meta.prior_credits_spent as number)} credits (kept in
                the pipeline archive, not used here)
                {hasTotal ? (
                  <>
                    , {fmtInt(meta.total_credits_spent as number)} in total
                  </>
                ) : null}
                .
              </>
            ) : null}
          </p>
          {(() => {
            const half = Math.ceil(provRows.length / 2);
            const parts: Array<{ rows: typeof provRows; total: boolean; caption: string }> = [
              { rows: provRows.slice(0, half), total: false, caption: `FortyGuard API requests, part 1 of 2: ${provRows.slice(0, half).length} requests.` },
              { rows: provRows.slice(half), total: true, caption: `FortyGuard API requests, part 2 of 2: ${provRows.slice(half).length} requests and the total.` },
            ];
            return (
              <div className="brief-prov-cols">
                {parts.map((part) => (
                  <table className="brief-table brief-prov-table" key={part.caption}>
                    <caption className="sr-only">{part.caption}</caption>
                    <thead>
                      <tr>
                        <th scope="col">Request</th>
                        <th scope="col">Activity ID</th>
                        <th scope="col" className="num">
                          Credits
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {part.rows.map((r) => (
                        <tr key={`${r.label}-${r.activityId}`}>
                          <th scope="row">{r.label}</th>
                          <td className="brief-activity">{r.activityId}</td>
                          <td className="num">{fmtInt(r.credits)}</td>
                        </tr>
                      ))}
                    </tbody>
                    {part.total && (
                      <tfoot>
                        <tr>
                          <th scope="row">Credits in this bundle</th>
                          <td />
                          <td className="num">{fmtInt(meta.credits_spent)}</td>
                        </tr>
                      </tfoot>
                    )}
                  </table>
                ))}
              </div>
            );
          })()}
          {hasCitations && (
            <>
              <h3 className="brief-h3 brief-h3--citations">Citations</h3>
              <ol className="brief-citations brief-cols-3">
                {meta.citations.map((c) => (
                  <li key={c.id}>
                    {c.label}. <a href={c.url}>{displayUrl(c.url)}</a>
                  </li>
                ))}
              </ol>
            </>
          )}
        </section>

        <footer className="brief-footer">
          <span>
            Heat Brief PHX. Static bundle schema {meta.schema_version}, methodology {meta.methodology_version}. Full
            interactive brief at the site root.
          </span>
          <span>Page 2 of 2</span>
        </footer>
      </article>
    </div>
  );
}
