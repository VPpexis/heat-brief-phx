import { loadBundle } from '@/lib/data';
import { HeatBriefProvider } from '@/components/HeatBriefUi';
import { SiteHeader } from '@/components/SiteHeader';
import { SiteFooter } from '@/components/SiteFooter';
import { MapPlate } from '@/components/MapPlate';
import { SiteLedger } from '@/components/SiteLedger';
import { ZoneShowButton } from '@/components/ZoneShowButton';
import { bandColor, isZonePopulated, linearTicks, rampColor, zoneColor, zonesBySeverity, zonesInLegendOrder } from '@/lib/scales';
import { fieldNotes, summarizeField } from '@/lib/findings';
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
  num,
  plural,
  score,
  sentenceCase,
  shortSiteName,
  tempFromF,
} from '@/lib/format';
import type { Meta, Zone } from '@/lib/types';

function displayUrl(url: string): string {
  return url.replace(/^https?:\/\//, '').replace(/\/$/, '');
}

function lonWest(value: number): string {
  return `${Math.abs(value).toFixed(4)}° W`;
}

function latNorth(value: number): string {
  return `${Math.abs(value).toFixed(4)}° N`;
}

function zoneColorForZone(zone: Zone, zones: Zone[]): string {
  const idx = zones.findIndex((z) => z.id === zone.id);
  return zoneColor(zone.label, idx === -1 ? 0 : idx);
}

export default function Page() {
  const bundle = loadBundle();
  const { meta, tiles, zones, sites, reference_points: referencePoints, heat_intelligence: hi, context, methodology } = bundle;
  const aoi = meta.aoi;
  const thresholdC = meta.exceedance_threshold_c;
  const thresholdF = cToF(thresholdC);
  const studyDateLong = fmtDate(meta.study_date, 'long');
  const studyDateWeekday = fmtDate(meta.study_date, 'weekday');
  const snapshot = `${meta.snapshot_time_local} ${meta.timezone_label}`;

  const field = summarizeField(tiles, zones);
  const notes = fieldNotes(bundle);
  const zoneNotes = notes.filter((n) => n.id === 'uniform' || n.id === 'zones');

  const zoneRows = zonesBySeverity(zones);
  const zoneTicks = linearTicks(0, methodology.bands[methodology.bands.length - 1]?.max ?? 100, 5);
  const zoneMax = zoneTicks[zoneTicks.length - 1] || 100;
  const zoneChartLabel = `Horizontal bar chart of mean Heat Severity Score by Heat Zone on a 0 to ${zoneMax} scale: ${zoneRows
    .map((z) => (isZonePopulated(z) ? `${z.label} ${score(z.mean_severity_score as number)}` : `${z.label} no tiles`))
    .join('; ')}.`;

  const citationNumber = new Map(meta.citations.map((c, i) => [c.id, i + 1]));

  const anchorTile = tiles.find((t) => t.id === hi.anchor_tile_id) ?? null;
  const anchorTemp = tempFromF(hi.anchor_snapshot_temp_f, 1);
  const analyses = listSentence(hi.analyses.map((s, i) => (i === 0 ? sentenceCase(s) : s.trim().toLowerCase())));
  const stripColor = anchorTile ? rampColor(anchorTile.severity_score / 100) : '#D0432B';

  const prov = meta.provenance;
  const siteName = (id: string) => shortSiteName(sites.find((s) => s.id === id)?.name ?? id);
  const provRows = [
    { label: 'Heatmap: Snapshot temperature', activityId: prov.heatmap_snapshot.activity_id, credits: prov.heatmap_snapshot.credits, fetchedAt: prov.heatmap_snapshot.fetched_at },
    { label: 'Heatmap: Exceedance hours', activityId: prov.heatmap_exceedance.activity_id, credits: prov.heatmap_exceedance.credits, fetchedAt: prov.heatmap_exceedance.fetched_at },
    ...prov.env_params.map((p) => ({ label: `Environmental parameters: ${siteName(p.site_id)}`, activityId: p.activity_id, credits: p.credits, fetchedAt: p.fetched_at })),
    ...prov.satellite.map((p) => ({ label: `Satellite land cover: ${siteName(p.site_id)}`, activityId: p.activity_id, credits: p.credits, fetchedAt: p.fetched_at })),
    { label: 'Heat Intelligence Report', activityId: prov.heat_intelligence.activity_id, credits: prov.heat_intelligence.credits, fetchedAt: prov.heat_intelligence.fetched_at },
  ];

  return (
    <HeatBriefProvider>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <SiteHeader />

      <main id="main">
        {/* ------------------------------------------------------------ */}
        {/* Masthead + interactive map plate                              */}
        {/* ------------------------------------------------------------ */}
        <section className="hero wrap" id="map" aria-labelledby="hero-title">
          <div className="plate">
            <div className="cartouche">
              <h1 className="hero-title" id="hero-title">
                Heat Brief <span>PHX</span>
              </h1>
              <p className="hero-aoi">
                {aoi.name}, {aoi.place}
              </p>
              <p className="hero-lede">
                Where was heat most severe in {aoi.name} on {studyDateLong}, and how do three Sites inside it compare? This
                brief maps the {snapshot} Snapshot and the hours each tile stayed above {num(thresholdC, 0)} °C (
                {num(thresholdF, 0)} °F), so planners can aim shade, cooling and outreach where the afternoon heat is worst.
              </p>
              <dl className="hero-meta">
                <dt>Study Date</dt>
                <dd>{studyDateWeekday}</dd>
                <dt>Snapshot</dt>
                <dd>{snapshot}</dd>
                <dt>Exceedance threshold</dt>
                <dd>
                  {sentenceCase(meta.exceedance_direction)} {num(thresholdC, 0)} °C ({num(thresholdF, 0)} °F)
                </dd>
                <dt>AOI area</dt>
                <dd>About {km2(aoi.approximate_area_km2)}</dd>
              </dl>
              <div className="hero-actions">
                <a className="btn btn--primary" href={meta.links.pdf_brief} download>
                  Download brief (PDF)
                </a>
                <a className="btn btn--secondary" href={meta.links.json_brief} download>
                  Download data (JSON)
                </a>
                <a className="link-btn hero-print-link" href="/brief/">
                  Open the printable web brief
                </a>
              </div>
              <p className="hero-note">
                Both files are precomputed for this AOI and Study Date. This page makes no live FortyGuard calls.
              </p>
            </div>

            <MapPlate
              tiles={tiles}
              zones={zones}
              aoi={aoi}
              sites={sites}
              referencePoints={referencePoints}
              bands={methodology.bands}
              thresholdC={thresholdC}
              exceedanceDirection={meta.exceedance_direction}
              snapshotTimeLocal={meta.snapshot_time_local}
              timezoneLabel={meta.timezone_label}
              studyDateLabel={fmtDate(meta.study_date, 'short')}
            />
          </div>
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Sites comparison                                              */}
        {/* ------------------------------------------------------------ */}
        <section className="section wrap" id="sites" aria-labelledby="sites-title">
          <div className="section-head">
            <h2 className="section-title" id="sites-title">
              How the three Sites compare
            </h2>
            <p className="section-lede">
              Each Site takes its heat readings from the tile that contains it. Apparent temperature is the lead comfort
              reading; Heat Severity Score and Heat Zone place the Site among every tile in this AOI. Select a pin on the map
              to jump to a Site, or use Show on map to find it on the plate.
            </p>
          </div>
          <SiteLedger
            sites={sites}
            tiles={tiles}
            zones={zones}
            referencePoints={referencePoints}
            bands={methodology.bands}
            thresholdC={thresholdC}
            exceedanceDirection={meta.exceedance_direction}
            snapshotTimeLocal={meta.snapshot_time_local}
            studyDateIso={meta.study_date}
          />
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Heat Zones                                                    */}
        {/* ------------------------------------------------------------ */}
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
          </div>

          {zoneNotes.length > 0 && (
            <div className="data-note" role="note">
              {zoneNotes.map((n) => (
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
                to this AOI and Study Date.
              </p>
              <ZoneShowButton />
            </figure>

            <div className="table-scroll" tabIndex={0} role="region" aria-label="Heat Zone summary table, scroll to see all columns">
              <table className="data-table zone-table">
                <caption className="sr-only">
                  Heat Zone summary: tile count, mean Heat Severity Score, mean Snapshot temperature in Celsius and Fahrenheit,
                  mean Exceedance hours, and score range for each Heat Zone. Zones without tiles show no values.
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
                            <span className="zone-swatch" style={{ background: zoneColorForZone(z, zones) }} aria-hidden="true" />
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

        {/* ------------------------------------------------------------ */}
        {/* Why this AOI (editorial context band)                         */}
        {/* ------------------------------------------------------------ */}
        <section className="why-band" id="why-aoi" aria-labelledby="why-title">
          <div className="wrap">
            <div className="section-head">
              <h2 className="section-title" id="why-title">
                Why this AOI
              </h2>
              <p className="section-lede">
                Four facts frame why Central City South is the focus of this brief. They come from public health, vulnerability
                and planning sources. None of them is an input to the Heat Severity Score, the bands or the Heat Zones.
              </p>
            </div>
            <ul className="why-grid">
              {context.why_this_aoi.map((item, i) => (
                <li className="why-item" key={i}>
                  <h3>{item.title}</h3>
                  <p>
                    {item.body}
                    {item.citation_ids.length > 0 && (
                      <span className="cite-refs">
                        {item.citation_ids.map((cid, j) => {
                          const n = citationNumber.get(cid);
                          if (!n) return null;
                          const cite = meta.citations[n - 1];
                          return (
                            <span key={cid}>
                              {j > 0 ? ', ' : ''}
                              <a className="cite-ref" href={`#cite-${cid}`} aria-label={`Citation ${n}: ${cite.label}`}>
                                [{n}]
                              </a>
                            </span>
                          );
                        })}
                      </span>
                    )}
                  </p>
                </li>
              ))}
            </ul>
            <p className="why-foot">
              Citation numbers jump to the full list under <a href="#citations">Citations</a> in the methodology.
            </p>
          </div>
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Heat Intelligence Report                                      */}
        {/* ------------------------------------------------------------ */}
        <section className="section wrap" id="heat-intelligence-report" aria-labelledby="hi-title">
          <div className="hi-layout">
            <div className="hi-copy">
              <h2 className="section-title" id="hi-title">
                Heat Intelligence Report
              </h2>
              <p>
                <span className="tag">Narrative context only</span>
              </p>
              <p className="section-lede">
                FortyGuard generated a separate Heat Intelligence Report anchored at the highest-scoring tile in this AOI. It
                is background narrative: not an input to the Heat Severity Score, the bands or the Heat Zones, and none of its
                numbers change the rankings in this brief.
              </p>
              <dl className="hi-facts">
                <dt>Anchor tile</dt>
                <dd>
                  <span className="mono">Tile {hi.anchor_tile_id}</span>
                  {anchorTile && (
                    <span className="hi-fact-sub">
                      Heat Severity Score {score(anchorTile.severity_score)}, {anchorTile.severity_band} band, Heat Zone{' '}
                      {anchorTile.zone_label}
                    </span>
                  )}
                </dd>
                <dt>Anchor location</dt>
                <dd>{latLon(hi.anchor_coordinates.lat, hi.anchor_coordinates.lon)}</dd>
                <dt>Anchor Snapshot temperature</dt>
                <dd>
                  {anchorTemp.c} ({anchorTemp.f})
                  <span className="hi-fact-sub">
                    Converted to °C from the report&apos;s {num(hi.anchor_snapshot_temp_f, 1)} °F value.
                  </span>
                </dd>
                <dt>Analyses in the report</dt>
                <dd>{analyses || 'Not listed'}</dd>
              </dl>
              {hi.summary && (
                <figure className="hi-quote">
                  <figcaption>Summary from the generated report</figcaption>
                  <blockquote>
                    <p>{hi.summary}</p>
                  </blockquote>
                </figure>
              )}
            </div>

            <aside className="hi-card" aria-label="Heat Intelligence Report download">
              <div
                className="hi-card__strip"
                style={{ background: `linear-gradient(90deg, ${stripColor} 0%, ${stripColor} 45%, var(--dusk) 100%)` }}
                aria-hidden="true"
              />
              <div className="hi-card__body">
                <h3 className="hi-card__title">{hi.title}</h3>
                <p className="hi-card__meta">
                  Vendor PDF anchored at {latLon(hi.anchor_coordinates.lat, hi.anchor_coordinates.lon)}, the highest-scoring
                  tile on the Study Date. The top strip shows that tile&apos;s position on the Heat Severity Score ramp.
                </p>
                <a className="btn btn--primary" href={hi.pdf_url} target="_blank" rel="noreferrer">
                  Download the Heat Intelligence Report (PDF)
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
                <p className="hi-card__note">Narrative context only. Never a scoring input.</p>
              </div>
            </aside>
          </div>
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Methodology, limitations and provenance                       */}
        {/* ------------------------------------------------------------ */}
        <section className="section wrap" id="method" aria-labelledby="method-title">
          <div className="section-head">
            <h2 className="section-title" id="method-title">
              Methodology, limitations and provenance
            </h2>
            <p className="section-lede">
              How the numbers were built, what they can and cannot say, and exactly which FortyGuard requests produced them.
            </p>
          </div>

          <div className="callout" role="note">
            <p>
              <strong>Read the score as relative.</strong> Heat Severity Score compares tiles within this AOI on this Study Date
              only. It measures heat exposure (Snapshot temperature and Exceedance) and never vulnerability, health risk or who
              lives on a tile.
            </p>
          </div>

          {notes.length > 0 && (
            <div className="method-notes">
              <h3 className="sub-title">What this bundle returned</h3>
              <ul className="plain-list">
                {notes.map((n) => (
                  <li key={n.id}>
                    <strong>{n.title}.</strong> {n.body}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="method-grid">
            <div>
              <div className="method-block">
                <h3 className="sub-title">Heat Severity Score</h3>
                <p>{methodology.score}</p>
                <div className="band-strip" role="list" aria-label="Heat Severity Bands">
                  {methodology.bands.map((b, i) => (
                    <div className="band-strip__item" role="listitem" key={b.label}>
                      <span className="band-strip__top">
                        <span className="band-swatch" style={{ ['--chip' as string]: bandColor(b, methodology.bands) }} />
                        {b.label}
                      </span>
                      <span className="band-strip__range">Score {bandRange(b, i === methodology.bands.length - 1)}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="method-block">
                <h3 className="sub-title">Heat Zones</h3>
                <p>{methodology.zones}</p>
                <ul className="zone-tags" aria-label="Heat Zone labels">
                  {zonesInLegendOrder(zones).map((z) => (
                    <li className="zone-tag" key={z.id}>
                      <span className="zone-swatch" style={{ background: zoneColorForZone(z, zones) }} aria-hidden="true" />
                      {z.label}
                      <span className="zone-tag-count">{z.tile_count === 0 ? 'no tiles' : plural(z.tile_count, 'tile')}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="method-block">
                <h3 className="sub-title">Units and rounding</h3>
                <p>
                  {methodology.units} Scores are rounded to one decimal place; temperatures are shown to one decimal in both
                  units. Anchor temperature is reported to the precision the environmental request used.
                </p>
              </div>
            </div>

            <div>
              <div className="method-block">
                <h3 className="sub-title">AOI scope</h3>
                <p>{aoi.description}</p>
                <p>
                  AOI bounds: west {lonWest(aoi.bounds.west)}, east {lonWest(aoi.bounds.east)}, south{' '}
                  {latNorth(aoi.bounds.south)}, north {latNorth(aoi.bounds.north)}. Centre{' '}
                  {latLon(aoi.center.lat, aoi.center.lon)}. Approximate area {km2(aoi.approximate_area_km2)}.
                </p>
              </div>
              <div className="method-block">
                <h3 className="sub-title">Limitations</h3>
                <ul className="plain-list">
                  {meta.limitations.map((l, i) => (
                    <li key={i}>{l}</li>
                  ))}
                </ul>
              </div>
              <div className="method-block">
                <h3 className="sub-title">Data caveats</h3>
                <ul className="plain-list">
                  {methodology.data_caveats.map((l, i) => (
                    <li key={i}>{l}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          <div className="provenance">
            <h3 className="sub-title">Provenance</h3>
            <p className="provenance-lede">
              Every heat reading in this brief was requested once from the FortyGuard API and cached for this static site.
              Credits spent: <strong>{fmtInt(meta.credits_spent)}</strong> across {provRows.length} requests. No FortyGuard
              calls run when you open the page, and no API key ships with it. Study Date {studyDateLong}; source: FortyGuard
              API.
            </p>
            <div
              className="table-scroll"
              tabIndex={0}
              role="region"
              aria-label="Provenance table, scroll to see all columns"
            >
              <table className="data-table provenance-table">
                <caption className="sr-only">
                  FortyGuard API requests used in this brief: input, activity ID, credits and fetch time in UTC.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Input</th>
                    <th scope="col">Activity ID</th>
                    <th scope="col" className="num">
                      Credits
                    </th>
                    <th scope="col">Fetched (UTC)</th>
                  </tr>
                </thead>
                <tbody>
                  {provRows.map((r) => (
                    <tr key={`${r.label}-${r.activityId}`}>
                      <th scope="row">{r.label}</th>
                      <td className="activity-cell mono">{r.activityId}</td>
                      <td className="num">{fmtInt(r.credits)}</td>
                      <td className="timestamp-cell">{fmtTimestampUtc(r.fetchedAt)}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <th scope="row">Total credits spent</th>
                    <td />
                    <td className="num">{fmtInt(meta.credits_spent)}</td>
                    <td />
                  </tr>
                </tfoot>
              </table>
            </div>

            <h3 className="sub-title" id="citations">
              Citations
            </h3>
            <ol className="citations">
              {meta.citations.map((c) => (
                <li key={c.id} id={`cite-${c.id}`}>
                  <span className="cite-label">{c.label}.</span>{' '}
                  <a className="cite-url" href={c.url} target="_blank" rel="noreferrer">
                    {displayUrl(c.url)}
                    <span className="sr-only"> (opens in a new tab)</span>
                  </a>
                </li>
              ))}
            </ol>
          </div>
        </section>
      </main>

      <SiteFooter meta={meta as Meta} />
    </HeatBriefProvider>
  );
}
