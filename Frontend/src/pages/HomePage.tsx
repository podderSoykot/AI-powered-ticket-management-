import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { searchTrips } from "../api/transport";
import { ApiError } from "../api/http";
import { DateCalendarField } from "../components/DateCalendarField";
import type { TripListItem } from "../api/types";

/** YYYY-MM-DD for `<input type="date">` using the user's local calendar (not UTC). */
function localDateInputValue(d = new Date()) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export function HomePage() {
  const nav = useNavigate();
  const [from, setFrom] = useState("Dhaka");
  const [to, setTo] = useState("Magura");
  const [date, setDate] = useState(() => localDateInputValue());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<TripListItem[] | null>(null);

  async function onSearch(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResults(null);
    try {
      const trips = await searchTrips(from.trim(), to.trim(), date.trim());
      setResults(trips);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Search failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page home-page">
      <section className="hero card">
        <h1>Find a bus</h1>
        <p className="muted">
          Search by where you get on and off along the bus line (any two stops on the same route, in order),
          plus travel date. Example: a Dhaka–Jessore bus can be found from Faridpur to Magura if those stops are
          on that schedule.
        </p>
        <form className="search-grid" onSubmit={onSearch}>
          <label>
            From
            <input value={from} onChange={(e) => setFrom(e.target.value)} required />
          </label>
          <label>
            To
            <input value={to} onChange={(e) => setTo(e.target.value)} required />
          </label>
          <DateCalendarField label="Travel date" value={date} onChange={setDate} required />
          <p className="muted small" style={{ gridColumn: "1 / -1" }}>
            Same as{" "}
            <code className="mono">{`GET /api/v1/transport/trips/search?from=…&to=…&date=…`}</code> — this
            form sends <code className="mono">date</code> as <code className="mono">YYYY-MM-DD</code>.{" "}
            <code className="mono">Joshore</code> matches Jessore. Slash dates in the API only are month/day (
            <code className="mono">04/11/2026</code> → 11 Apr 2026).
          </p>
          <div className="search-actions">
            <button type="submit" className="btn primary" disabled={loading}>
              {loading ? "Searching…" : "Search"}
            </button>
          </div>
        </form>
        {error && <p className="error-banner">{error}</p>}
      </section>

      {results && (
        <section className="card results">
          <h2>{results.length} trip(s)</h2>
          {results.length === 0 ? (
            <p className="muted">No buses for this route and date. Try another date or cities.</p>
          ) : (
            <ul className="trip-table">
              <li className="trip-head">
                <span>Bus</span>
                <span>Departs</span>
                <span>Arrives</span>
                <span>Seats left</span>
                <span>Price</span>
                <span />
              </li>
              {results.map((t) => (
                <li key={t.id} className="trip-row">
                  <span className="strong">
                    {t.bus_name}
                    <span className="muted small" style={{ display: "block", fontWeight: 400 }}>
                      #{t.bus_number} · {t.license_number}
                    </span>
                  </span>
                  <span>{fmt(t.departs_at)}</span>
                  <span>{fmt(t.arrives_at)}</span>
                  <span>{t.available_seats}</span>
                  <span>৳{t.ticket_price}</span>
                  <span>
                    <button
                      type="button"
                      className="btn small primary"
                      onClick={() => nav(`/trips/${t.id}`)}
                    >
                      Select seats
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}

function fmt(iso: string) {
  try {
    return new Date(iso).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return iso;
  }
}
