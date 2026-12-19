import type { Meta } from '@/lib/types';
import { cToF, fmtDate, fmtInt, fmtTimestampUtc, num } from '@/lib/format';

export function SiteFooter({ meta }: { meta: Meta }) {
  const thresholdC = meta.exceedance_threshold_c;
  const aoi = meta.aoi;

  return (
    <footer className="site-footer">
      <div className="wrap footer-grid">
        <div>
          <p className="footer-brand">Heat Brief PHX</p>
          <p className="footer-line">
            A static heat decision brief for {aoi.name}, {aoi.place}. Study Date {fmtDate(meta.study_date, 'long')}. Snapshot{' '}
            {meta.snapshot_time_local} {meta.timezone_label}. Exceedance counts hours strictly {meta.exceedance_direction}{' '}
            {num(thresholdC, 0)} °C ({num(cToF(thresholdC), 0)} °F).
          </p>
        </div>
        <nav aria-label="Downloads and routes">
          <ul className="footer-links">
            <li>
              <a href={meta.links.pdf_brief} download>
                Download brief (PDF)
              </a>
            </li>
            <li>
              <a href={meta.links.json_brief} download>
                Download data (JSON)
              </a>
            </li>
            <li>
              <a href="/brief/">Printable web brief</a>
            </li>
            <li>
              <a href="#top">Back to top</a>
            </li>
          </ul>
        </nav>
        <div className="footer-meta">
          <p>
            Heat data: FortyGuard API, requested once and precomputed into this static site. Credits spent:{' '}
            {fmtInt(meta.credits_spent)}. No FortyGuard calls run when you open this page.
          </p>
          <p>
            Basemap: Esri World Light Gray Base (Esri, HERE, Garmin, © OpenStreetMap contributors, GIS User Community). Bundle
            schema {meta.schema_version}, methodology {meta.methodology_version}. Generated {fmtTimestampUtc(meta.generated_at)}.
          </p>
        </div>
      </div>
    </footer>
  );
}
