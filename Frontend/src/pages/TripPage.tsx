import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { createBooking, getTrip } from "../api/transport";
import { ApiError } from "../api/http";
import type { BookingCreatePayload, TripDetailOut } from "../api/types";
import { SeatMap } from "../components/SeatMap";
import { useAuth } from "../context/AuthContext";

export function TripPage() {
  const { tripId } = useParams<{ tripId: string }>();
  const id = Number(tripId);
  const { user } = useAuth();

  const [trip, setTrip] = useState<TripDetailOut | null>(null);
  const [loadErr, setLoadErr] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [booking, setBooking] = useState(false);
  const [bookErr, setBookErr] = useState<string | null>(null);
  const [bookOk, setBookOk] = useState<string | null>(null);
  const [boardingStop, setBoardingStop] = useState("");
  const [alightStop, setAlightStop] = useState("");

  useEffect(() => {
    if (!Number.isFinite(id)) return;
    let cancelled = false;
    (async () => {
      try {
        const t = await getTrip(id);
        if (!cancelled) setTrip(t);
      } catch (e) {
        if (!cancelled)
          setLoadErr(e instanceof ApiError ? e.message : "Could not load trip");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  const seatsSorted = useMemo(
    () => Array.from(selected).sort((a, b) => a - b),
    [selected]
  );

  function toggleSeat(n: number) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(n)) next.delete(n);
      else next.add(n);
      return next;
    });
  }

  async function onBook(e: FormEvent) {
    e.preventDefault();
    if (!trip || seatsSorted.length === 0) return;
    const b = boardingStop.trim();
    const a = alightStop.trim();
    if ((b && !a) || (!b && a)) {
      setBookErr("Enter both boarding stop and alighting stop, or leave both empty for a generic seat booking.");
      return;
    }
    setBooking(true);
    setBookErr(null);
    setBookOk(null);
    try {
      const idem = crypto.randomUUID?.() ?? String(Date.now());
      const payload: BookingCreatePayload = {
        trip_id: trip.id,
        passengers: seatsSorted.map((seat_number) => ({
          seat_number,
          passenger_name: name.trim(),
          passenger_phone: phone.trim(),
          passenger_email: email.trim() || null,
        })),
        payment_method: "pay_later",
        payment_status: "pending",
      };
      if (b && a) {
        payload.boarding_stop = b;
        payload.alight_stop = a;
      }
      const out = await createBooking(payload, idem);
      setBookOk(`Booked. Ticket code: ${out.ticket_code}`);
      setSelected(new Set());
    } catch (err) {
      setBookErr(err instanceof ApiError ? err.message : "Booking failed");
    } finally {
      setBooking(false);
    }
  }

  if (!Number.isFinite(id)) {
    return <p className="muted">Invalid trip.</p>;
  }
  if (loadErr) {
    return (
      <p className="error-banner">
        {loadErr} <Link to="/">Back to search</Link>
      </p>
    );
  }
  if (!trip) return <p className="muted">Loading trip…</p>;

  return (
    <div className="page trip-page">
      <nav className="crumbs">
        <Link to="/">Search</Link> / Trip #{trip.id}
      </nav>
      <section className="card trip-summary">
        <h1>{trip.bus_name}</h1>
        <p className="muted small">
          Bus {trip.bus_number} · Licence {trip.license_number}
        </p>
        <p className="route-line">
          {(trip.path?.length
            ? trip.path.join(" → ")
            : [trip.origin, ...(trip.stops ?? []), trip.destination].join(" → ")) || "—"}
        </p>
        <div className="meta-grid">
          <div>
            <small>Departs</small>
            <strong>{new Date(trip.departs_at).toLocaleString()}</strong>
          </div>
          <div>
            <small>Arrives</small>
            <strong>{new Date(trip.arrives_at).toLocaleString()}</strong>
          </div>
          <div>
            <small>Price / seat</small>
            <strong>৳{trip.ticket_price}</strong>
          </div>
          <div>
            <small>Available</small>
            <strong>{trip.available_seats}</strong>
          </div>
        </div>
      </section>

      <section className="card">
        <h2>Seat map</h2>
        <p className="muted">Green = available. Click seats, then confirm below.</p>
        <SeatMap seatMap={trip.seat_map} selected={selected} onToggle={toggleSeat} />
      </section>

      {user ? (
        <section className="card book-card">
          <h2>Booking</h2>
          <p className="muted">
            Selected seats: {seatsSorted.length ? seatsSorted.join(", ") : "—"}
          </p>
          <form className="book-form" onSubmit={onBook}>
            <label>
              Passenger name
              <input value={name} onChange={(e) => setName(e.target.value)} required />
            </label>
            <label>
              Phone
              <input value={phone} onChange={(e) => setPhone(e.target.value)} required />
            </label>
            <label>
              Email (optional)
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <p className="muted small">
              Optional: record which stops you are travelling between (names must match the route list above,
              in order). Leave blank if you only need seats on this trip.
            </p>
            <label>
              Boarding stop (optional)
              <input
                list="trip-stop-path"
                value={boardingStop}
                onChange={(e) => setBoardingStop(e.target.value)}
                placeholder="e.g. same spelling as in route"
              />
            </label>
            <label>
              Alighting stop (optional)
              <input
                list="trip-stop-path"
                value={alightStop}
                onChange={(e) => setAlightStop(e.target.value)}
                placeholder="must come after boarding on the route"
              />
            </label>
            <datalist id="trip-stop-path">
              {(trip.path?.length ? trip.path : [trip.origin, ...(trip.stops ?? []), trip.destination]).map(
                (p) => (
                  <option key={p} value={p} />
                )
              )}
            </datalist>
            <button
              type="submit"
              className="btn primary"
              disabled={booking || seatsSorted.length === 0}
            >
              {booking ? "Booking…" : "Confirm booking"}
            </button>
          </form>
          {bookErr && <p className="error-banner">{bookErr}</p>}
          {bookOk && <p className="success-banner">{bookOk}</p>}
        </section>
      ) : (
        <section className="card muted">
          <p>
            <Link to="/login">Log in</Link> to book seats.
          </p>
        </section>
      )}
    </div>
  );
}
