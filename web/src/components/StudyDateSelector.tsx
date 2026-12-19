'use client';

import { useHeatBriefUi } from './HeatBriefUi';
import { fmtDate, fmtDayMonth } from '@/lib/format';

/**
 * Study Date selector: three pressed-state buttons (one per dated Snapshot
 * in the bundle). Picking a date re-scores nothing — it switches the map,
 * Heat Zones, tile readings and notes to that date's observation, while Site
 * readings stay anchored to the primary Study Date.
 *
 * Keyboard: native buttons in a labelled group; Tab reaches each tab and
 * Enter/Space selects it. The status line is a polite live region, so the
 * change is announced without moving focus.
 */
export function StudyDateSelector() {
  const { dates, studyDate, setStudyDate } = useHeatBriefUi();
  const selected = dates.find((d) => d.iso === studyDate) ?? dates[dates.length - 1];
  const primary = dates.find((d) => d.primary) ?? dates[dates.length - 1];
  const isPrimary = selected.iso === primary.iso;

  return (
    <div className="date-picker" id="study-dates">
      <div className="date-picker__head">
        <span className="date-picker__label" id="study-date-label">
          Study Date
        </span>
        <span className="date-picker__hint">Switches the map, Heat Zones and tile readings</span>
      </div>
      <div className="date-tabs" role="group" aria-labelledby="study-date-label">
        {dates.map((d) => (
          <button
            key={d.iso}
            type="button"
            className="date-tab"
            aria-pressed={d.iso === studyDate}
            aria-label={`${fmtDate(d.iso, 'long')}${d.primary ? ', primary Study Date' : ''}`}
            onClick={() => setStudyDate(d.iso)}
          >
            <span className="date-tab__year" aria-hidden="true">
              {d.label}
            </span>
            <span className="date-tab__day" aria-hidden="true">
              {fmtDayMonth(d.iso)}
            </span>
          </button>
        ))}
      </div>
      <p className="date-picker__status" role="status">
        Showing <strong>{fmtDate(selected.iso, 'long')}</strong>
        {isPrimary ? ', the primary Study Date.' : `. Site readings stay on ${fmtDate(primary.iso, 'long')}.`}
      </p>
    </div>
  );
}
