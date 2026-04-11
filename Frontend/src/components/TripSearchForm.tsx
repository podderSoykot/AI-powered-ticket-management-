import { FormEvent, useId } from "react";
import { DateCalendarField } from "./DateCalendarField";
import { addDaysToYmd, localDateInputValue } from "../lib/dateLocal";
import { POPULAR_ROUTE_CHIPS, STOP_SUGGESTIONS } from "../lib/stopSuggestions";

export type TripSearchFormProps = {
  from: string;
  to: string;
  date: string;
  onFromChange: (v: string) => void;
  onToChange: (v: string) => void;
  onDateChange: (v: string) => void;
  onSubmit: (e: FormEvent) => void;
  loading?: boolean;
  submitLabel?: string;
  /** Long API help text (home only). */
  showDeveloperHint?: boolean;
};

export function TripSearchForm({
  from,
  to,
  date,
  onFromChange,
  onToChange,
  onDateChange,
  onSubmit,
  loading,
  submitLabel = "Search buses",
  showDeveloperHint,
}: TripSearchFormProps) {
  const uid = useId();
  const listId = `stops-${uid.replace(/[^a-zA-Z0-9_-]/g, "")}`;

  function swapStops() {
    onFromChange(to);
    onToChange(from);
  }

  const today = localDateInputValue();
  const tomorrow = addDaysToYmd(today, 1);

  return (
    <div className="trip-search-panel">
      <form className="trip-search-form" onSubmit={onSubmit}>
        <div className="trip-search-fields">
          <div className="stop-field">
            <label htmlFor={`${uid}-from`}>From</label>
            <div className="stop-field-input-wrap">
              <input
                id={`${uid}-from`}
                name="from"
                type="text"
                value={from}
                onChange={(e) => onFromChange(e.target.value)}
                list={listId}
                placeholder="City or stop"
                autoComplete="off"
                required
                className="stop-field-input"
              />
            </div>
          </div>

          <button
            type="button"
            className="btn swap-stops-btn"
            onClick={swapStops}
            title="Swap from and to"
            aria-label="Swap from and to cities"
          >
            ⇄
          </button>

          <div className="stop-field">
            <label htmlFor={`${uid}-to`}>To</label>
            <div className="stop-field-input-wrap">
              <input
                id={`${uid}-to`}
                name="to"
                type="text"
                value={to}
                onChange={(e) => onToChange(e.target.value)}
                list={listId}
                placeholder="City or stop"
                autoComplete="off"
                required
                className="stop-field-input"
              />
            </div>
          </div>

          <div className="trip-search-date">
            <DateCalendarField label="Travel date" value={date} onChange={onDateChange} required min={today} />
            <div className="date-quick-row" role="group" aria-label="Quick dates">
              <button type="button" className="chip" onClick={() => onDateChange(today)}>
                Today
              </button>
              <button type="button" className="chip" onClick={() => onDateChange(tomorrow)}>
                Tomorrow
              </button>
            </div>
          </div>
        </div>

        <datalist id={listId}>
          {STOP_SUGGESTIONS.map((s) => (
            <option key={s} value={s} />
          ))}
        </datalist>

        <div className="route-chips" role="group" aria-label="Popular routes">
          <span className="route-chips-label">Popular</span>
          <div className="route-chips-inner">
            {POPULAR_ROUTE_CHIPS.map((r) => (
              <button
                key={r.label}
                type="button"
                className="chip chip-route"
                onClick={() => {
                  onFromChange(r.from);
                  onToChange(r.to);
                }}
              >
                {r.label}
              </button>
            ))}
          </div>
        </div>

        <div className="trip-search-actions">
          <button type="submit" className="btn primary trip-search-submit" disabled={loading}>
            {loading ? "Searching…" : submitLabel}
          </button>
        </div>
      </form>

      {showDeveloperHint ? (
        <details className="search-dev-hint muted small">
          <summary>API & date formats</summary>
          <p>
            Same as{" "}
            <code className="mono">{`GET /api/v1/transport/trips/search?from=…&to=…&date=…`}</code> —{" "}
            <code className="mono">date</code> is sent as <code className="mono">YYYY-MM-DD</code>.{" "}
            <code className="mono">Joshore</code> matches Jessore. Slash dates in the API use month/day (
            <code className="mono">04/11/2026</code> → 11 Apr 2026).
          </p>
        </details>
      ) : null}
    </div>
  );
}
