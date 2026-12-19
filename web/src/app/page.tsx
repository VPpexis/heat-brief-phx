import { loadBundle } from '@/lib/data';
import { HeatBriefProvider } from '@/components/HeatBriefUi';
import { SiteHeader } from '@/components/SiteHeader';
import { SiteFooter } from '@/components/SiteFooter';
import { MapPlate } from '@/components/MapPlate';
import { SiteLedger } from '@/components/SiteLedger';
import { HeatZonesSection } from '@/components/HeatZonesSection';
import { StudyDateSelector } from '@/components/StudyDateSelector';
import { bandColor, rampColor, zoneColor, zonesInLegendOrder } from '@/lib/scales';
import { fieldNotes, primaryObservation } from '@/lib/findings';
import {
  bandRange,
  cToF,
  fmtDate,
  fmtInt,
  fmtTimestampUtc,
  km2,
  latLon,
  listSentence,
  num,
  plural,
  score,
  sentenceCase,
  shortSiteName,
  studyDatesLine,
  tempFromF,
} from '@/lib/format';
import type { Meta, StudyDateOption } from '@/lib/types';

function displayUrl(url: string): string {
  return url.replace(/^https?:\/\//, '').replace(/\/$/, '');
}

function lonWest(value: number): string {
  return `${Math.abs(value).toFixed(4)}° W`;
}

function latNorth(value: number): string {
  return `${Math.abs(value).toFixed(4)}° N`;
}

const NUMBER_WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];

export default function Page() {
  const bundle = loadBundle();
  const { meta, sites, reference_points: referencePoints, heat_intelligence: hi, methodology, observations } = bundle;
  const aoi = meta.aoi;
  const primaryDate = meta.study_date;
  const primaryObs = primaryObservation(bundle);
  const tiles = primaryObs.tiles;
  const zones = primaryObs.zones;
  const thresholdC = meta.exceedance_threshold_c;
  const thresholdF = cToF(thresholdC);
  const studyDateLong = fmtDate(primaryDate, 'long');
  const snapshot = `${meta.snapshot_time_local} ${meta.timezone_label}`;

  const dateOptions: StudyDateOption[] = observations.map((o) => ({
    iso: o.study_date,
    label: o.label,
    primary: o.study_date === primaryDate,
  }));
  const dateCount = dateOptions.length;
  const countWord = NUMBER_WORDS[dateCount] ?? String(dateCount);
  const siteWord = NUMBER_WORDS[sites.length] ?? String(sites.length);
  const datesLine = studyDatesLine(dateOptions);
  const lede =
    dateCount === 1
      ? `Where was heat most severe in ${aoi.name} on ${studyDateLong}, and how do the ${siteWord} Sites compare? This brief maps the ${snapshot} Snapshot and the hours each tile stayed above ${num(thresholdC, 0)} °C (${num(thresholdF, 0)} °F), so planners can aim shade, cooling and outreach where the afternoon heat is worst.`
      : `Where was heat most severe in ${aoi.name} on ${studyDateLong}, and how do the ${siteWord} Sites compare? This brief maps the ${snapshot} Snapshot on ${countWord} Study Dates (${datesLine}) and counts the hours each tile stayed above ${num(thresholdC, 0)} °C (${num(thresholdF, 0)} °F). Switch the Study Date to compare years; each date is scored only against its own tiles.`;

  const notes = fieldNotes({ aoi, sites, tiles, zones, studyDate: primaryDate });

  const zoneRows = zonesInLegendOrder(zones);
  const zoneColorForZone = (id: number, label: string) => {
    const idx = zones.findIndex((z) => z.id === id);
    return zoneColor(label, idx === -1 ? 0 : idx);
  };

  const anchorTile = tiles.find((t) => t.id === hi.anchor_tile_id) ?? null;
  const anchorTemp = tempFromF(hi.anchor_snapshot_temp_f, 1);
  const analyses = listSentence(hi.analyses.map((s, i) => (i === 0 ? sentenceCase(s) : s.trim().toLowerCase())));
  const stripColor = anchorTile ? rampColor(anchorTile.severity_score / 100) : '#D0432B';

  const prov = meta.provenance;
  const siteNameById = (id: string) => shortSiteName(sites.find((s) => s.id === id)?.name ?? id);
  const provRows = [
    ...prov.heatmaps.flatMap((h) => {
      const day = fmtDate(h.study_date, 'short');
      return [
        { label: `Snapshot heatmap: ${day}`, activityId: h.snapshot.activity_id, credits: h.snapshot.credits, fetchedAt: h.snapshot.fetched_at },
        { label: `Exceedance heatmap: ${day}`, activityId: h.exceedance.activity_id, credits: h.exceedance.credits, fetchedAt: h.exceedance.fetched_at },
      ];
    }),
    ...prov.env_params.map((p) => ({ label: `Environmental parameters: ${siteNameById(p.site_id)}`, activityId: p.activity_id, credits: p.credits, fetchedAt: p.fetched_at })),
    ...prov.satellite.map((p) => ({ label: `Satellite land cover: ${siteNameById(p.site_id)}`, activityId: p.activity_id, credits: p.credits, fetchedAt: p.fetched_at })),
    { label: 'Heat Intelligence Report', activityId: prov.heat_intelligence.activity_id, credits: prov.heat_intelligence.credits, fetchedAt: prov.heat_intelligence.fetched_at },
  ];
  const hasPrior = typeof meta.prior_credits_spent === 'number';
  const hasTotal = typeof meta.total_credits_spent === 'number';

  return (
    <HeatBriefProvider dates={dateOptions} primaryDate={primaryDate} observations={observations}>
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
              <p className="hero-lede">{lede}</p>

              <StudyDateSelector />

              <dl className="hero-meta">
                <dt>Study Dates</dt>
                <dd>{datesLine}</dd>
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
                Downloads and the printable brief are precomputed for this AOI and{' '}
                {dateCount === 1 ? 'its Study Date' : `all ${countWord} Study Dates`}. This page makes no live FortyGuard
                calls.
              </p>
            </div>

            <MapPlate
              aoi={aoi}
              sites={sites}
              referencePoints={referencePoints}
              bands={methodology.bands}
              thresholdC={thresholdC}
              exceedanceDirection={meta.exceedance_direction}
              snapshotTimeLocal={meta.snapshot_time_local}
              timezoneLabel={meta.timezone_label}
            />
          </div>
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Sites comparison (primary Study Date)                         */}
        {/* ------------------------------------------------------------ */}
        <section className="section wrap" id="sites" aria-labelledby="sites-title">
          <div className="section-head">
            <h2 className="section-title" id="sites-title">
              How the {siteWord} Sites compare
            </h2>
            <p className="section-lede">
              Site readings, apparent temperature and land cover are anchored to the primary Study Date,{' '}
              {studyDateLong}. Each Site takes its heat readings from the tile that contains it; Heat Severity Score and
              Heat Zone place it among every tile in this AOI on that date. The small table in each column shows how the same
              Site&apos;s tile scored on every Study Date in this brief. Select a pin on the map to jump to a Site, or use
              Show on map to find it on the plate.
            </p>
          </div>
          <SiteLedger
            sites={sites}
            referencePoints={referencePoints}
            bands={methodology.bands}
            thresholdC={thresholdC}
            exceedanceDirection={meta.exceedance_direction}
            snapshotTimeLocal={meta.snapshot_time_local}
            dates={dateOptions}
          />
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Heat Zones (selected Study Date)                              */}
        {/* ------------------------------------------------------------ */}
        <HeatZonesSection aoi={aoi} sites={sites} bands={methodology.bands} />

        {/* ------------------------------------------------------------ */}
        {/* Heat Intelligence Report (primary Study Date)                 */}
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
                FortyGuard generated a separate Heat Intelligence Report anchored at the highest-scoring tile on the
                primary Study Date, {studyDateLong}. It is background narrative: not an input to the Heat Severity Score,
                the bands or the Heat Zones, and none of its numbers change the rankings in this brief.
              </p>
              <dl className="hi-facts">
                <dt>Anchor tile</dt>
                <dd>
                  <span className="mono">Tile {hi.anchor_tile_id}</span>
                  {anchorTile && (
                    <span className="hi-fact-sub">
                      Heat Severity Score {score(anchorTile.severity_score)}, {anchorTile.severity_band} band, Heat Zone{' '}
                      {anchorTile.zone_label} on {fmtDate(primaryDate, 'short')}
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
                  tile of the primary Study Date ({fmtDate(primaryDate, 'short')}). The top strip shows that tile&apos;s
                  position on the Heat Severity Score ramp.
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
              <strong>Read the score as relative.</strong> Heat Severity Score compares tiles within this AOI and one
              Study Date only; each of the {plural(dateCount, 'Study Date')} is scored separately against its own tiles.
              It measures heat exposure (Snapshot temperature and Exceedance) and never vulnerability, health risk or who
              lives on a tile.
            </p>
          </div>

          {notes.length > 0 && (
            <div className="method-notes">
              <h3 className="sub-title">What the primary Study Date returned ({fmtDate(primaryDate, 'short')})</h3>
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
                <ul className="zone-tags" aria-label={`Heat Zone labels and tile counts on ${fmtDate(primaryDate, 'long')}`}>
                  {zoneRows.map((z) => (
                    <li className="zone-tag" key={z.id}>
                      <span className="zone-swatch" style={{ background: zoneColorForZone(z.id, z.label) }} aria-hidden="true" />
                      {z.label}
                      <span className="zone-tag-count">{z.tile_count === 0 ? 'no tiles' : plural(z.tile_count, 'tile')}</span>
                    </li>
                  ))}
                </ul>
                <p className="zone-tags-note">
                  Tile counts shown are for the primary Study Date, {fmtDate(primaryDate, 'short')}; each Study Date has its
                  own zone counts.
                </p>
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
              Every reading in this brief is precomputed from {provRows.length} FortyGuard API requests: Snapshot and
              Exceedance heatmaps for each Study Date, environmental parameters for each Site, satellite land cover, and the
              Heat Intelligence Report. Credits spent: <strong>{fmtInt(meta.credits_spent)}</strong> in this bundle
              {hasPrior ? (
                <>
                  , plus {fmtInt(meta.prior_credits_spent as number)} spent on the superseded earlier release (kept in the
                  pipeline archive and not used here)
                  {hasTotal ? (
                    <>
                      , for <strong>{fmtInt(meta.total_credits_spent as number)}</strong> in total
                    </>
                  ) : null}
                </>
              ) : null}
              . No FortyGuard calls run when you open the page, and no API key ships with it. Source: FortyGuard API.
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
                    <th scope="row">Credits in this bundle ({provRows.length} requests)</th>
                    <td />
                    <td className="num">{fmtInt(meta.credits_spent)}</td>
                    <td />
                  </tr>
                  {hasPrior && (
                    <tr>
                      <th scope="row">Earlier release (legacy, kept in the pipeline archive; not used here)</th>
                      <td />
                      <td className="num">{fmtInt(meta.prior_credits_spent as number)}</td>
                      <td />
                    </tr>
                  )}
                  {hasTotal && (
                    <tr>
                      <th scope="row">Total including the earlier release</th>
                      <td />
                      <td className="num">{fmtInt(meta.total_credits_spent as number)}</td>
                      <td />
                    </tr>
                  )}
                </tfoot>
              </table>
            </div>

            {meta.citations.length > 0 && (
              <>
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
              </>
            )}
          </div>
        </section>
      </main>

      <SiteFooter meta={meta as Meta} />
    </HeatBriefProvider>
  );
}
