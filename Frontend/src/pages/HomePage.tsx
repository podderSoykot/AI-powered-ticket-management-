import { FormEvent, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { searchTrips } from "../api/transport";
import { ApiError } from "../api/http";
import { TripSearchForm } from "../components/TripSearchForm";
import type { TripListItem } from "../api/types";
import { localDateInputValue } from "../lib/dateLocal";

type SortKey = "departure" | "price_low" | "seats";

export function HomePage() {
  const nav = useNavigate();
  const [from, setFrom] = useState("Dhaka");
  const [to, setTo] = useState("Magura");
  const [date, setDate] = useState(() => localDateInputValue());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<TripListItem[] | null>(null);
  const [sortBy, setSortBy] = useState<SortKey>("departure");

  const sortedResults = useMemo(() => {
    if (!results?.length) return results;
    const arr = [...results];
    if (sortBy === "departure") {
      arr.sort((a, b) => new Date(a.departs_at).getTime() - new Date(b.departs_at).getTime());
    } else if (sortBy === "price_low") {
      arr.sort((a, b) => Number(a.ticket_price) - Number(b.ticket_price));
    } else {
      arr.sort((a, b) => b.available_seats - a.available_seats);
    }
    return arr;
  }, [results, sortBy]);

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
      <section className="hero hero-search card">
        <p className="hero-eyebrow">Bus tickets</p>
        <h1>Where are you going?</h1>
        <p className="muted hero-lead">
          Pick any two stops on the same route (in order) and your travel date. Example: a Dhaka–Jessore schedule
          can be booked Faridpur → Magura if both appear on that line.
        </p>
        <TripSearchForm
          from={from}
          to={to}
          date={date}
          onFromChange={setFrom}
          onToChange={setTo}
          onDateChange={setDate}
          onSubmit={onSearch}
          loading={loading}
          submitLabel="Search buses"
          showDeveloperHint
        />
        {error && <p className="error-banner">{error}</p>}
      </section>

      {sortedResults && (
        <section className="search-results-section">
          <header className="results-toolbar card">
            <div>
              <h2 className="results-title">{sortedResults.length} trip{sortedResults.length === 1 ? "" : "s"}</h2>
              <p className="muted small">
                {from} → {to} · {date}
              </p>
            </div>
            {sortedResults.length > 0 ? (
              <label className="sort-field">
                <span className="muted small">Sort by</span>
                <select value={sortBy} onChange={(e) => setSortBy(e.target.value as SortKey)}>
                  <option value="departure">Departure (earliest first)</option>
                  <option value="price_low">Price (lowest first)</option>
                  <option value="seats">Most seats left</option>
                </select>
              </label>
            ) : null}
          </header>

          {sortedResults.length === 0 ? (
            <div className="card results-empty">
              <p className="muted">No buses for this route and date.</p>
              <p className="small muted">Try another date, swap cities, or pick a popular route above.</p>
            </div>
          ) : (
            <div className="trip-results-grid">
              {sortedResults.map((t) => (
                <article key={t.id} className="trip-card">
                  <div className="trip-card-top">
                    <div className="trip-card-bus">
                      <span className="trip-card-name">{t.bus_name}</span>
                      <span className="muted small trip-card-fleet">
                        {(t.bus_type || "bus").toUpperCase()} · #{t.bus_number} · {t.license_number}
                      </span>
                    </div>
                    <span className="trip-card-price">৳{t.ticket_price}</span>
                  </div>
                  <p className="trip-card-path muted small" title="Route path">
                    {(t.path ?? []).join(" → ")}
                  </p>
                  <dl className="trip-card-meta">
                    <div>
                      <dt>Departs</dt>
                      <dd>{fmt(t.departs_at)}</dd>
                    </div>
                    <div>
                      <dt>Arrives</dt>
                      <dd>{fmt(t.arrives_at)}</dd>
                    </div>
                    <div>
                      <dt>Seats left</dt>
                      <dd>{t.available_seats}</dd>
                    </div>
                  </dl>
                  <button
                    type="button"
                    className="btn primary trip-card-cta"
                    onClick={() => nav(`/trips/${t.id}`)}
                  >
                    Select seats
                  </button>
                </article>
              ))}
            </div>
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
