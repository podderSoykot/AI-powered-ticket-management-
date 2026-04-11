import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { createBooking, getTrip } from "../api/transport";
import { ApiError, getToken } from "../api/http";
import { apiUrl } from "../config";
import type { BookingCreatePayload, BookingOut, TripDetailOut } from "../api/types";
import { SeatMap } from "../components/SeatMap";
import { useAuth } from "../context/AuthContext";

type PaymentChoice = "pay_later" | "bkash";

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
  const [paymentChoice, setPaymentChoice] = useState<PaymentChoice>("bkash");
  const [booking, setBooking] = useState(false);
  const [bookErr, setBookErr] = useState<string | null>(null);
  const [bookOk, setBookOk] = useState<string | null>(null);
  const [completedBooking, setCompletedBooking] = useState<BookingOut | null>(null);
  const [boardingStop, setBoardingStop] = useState("");
  const [alightStop, setAlightStop] = useState("");
  const [printErr, setPrintErr] = useState<string | null>(null);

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

  useEffect(() => {
    if (!user) return;
    setName((n) => (n.trim() ? n : user.full_name || ""));
    setEmail((em) => (em.trim() ? em : user.email || ""));
  }, [user]);

  const seatsSorted = useMemo(
    () => Array.from(selected).sort((a, b) => a - b),
    [selected]
  );

  const staffCounter =
    !!user &&
    (user.role === "agent" || user.role === "admin") &&
    name.trim().length >= 2 &&
    phone.trim().length >= 10 &&
    email.includes("@");

  const totalBdt = useMemo(() => {
    if (!trip || seatsSorted.length === 0) return 0;
    return Number(trip.ticket_price) * seatsSorted.length;
  }, [trip, seatsSorted]);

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
    setCompletedBooking(null);
    setPrintErr(null);
    try {
      const idem = crypto.randomUUID?.() ?? String(Date.now());
      const nm = name.trim();
      const ph = phone.trim();
      const em = email.trim();
      const passengerEmail = em || user?.email || null;

      const payLater = staffCounter || paymentChoice === "pay_later";
      const payload: BookingCreatePayload = {
        trip_id: trip.id,
        passengers: seatsSorted.map((seat_number) => ({
          seat_number,
          passenger_name: nm,
          passenger_phone: ph,
          passenger_email: passengerEmail,
        })),
        payment_method: payLater ? "pay_later" : "bkash",
        payment_status: payLater ? "pending" : "paid",
      };
      if (b && a) {
        payload.boarding_stop = b;
        payload.alight_stop = a;
      }
      if (staffCounter) {
        payload.walk_in_buyer = { full_name: nm, phone: ph, email: em };
      }
      const out = await createBooking(payload, idem);
      setCompletedBooking(out);
      setBookOk(
        out.payment_status === "paid"
          ? `Booked and marked paid (${out.payment_method}). Ticket code: ${out.ticket_code}`
          : `Booked. Ticket code: ${out.ticket_code} — complete payment later or at the counter.`
      );
      setSelected(new Set());
    } catch (err) {
      setBookErr(err instanceof ApiError ? err.message : "Booking failed");
    } finally {
      setBooking(false);
    }
  }

  async function onPrintTicket() {
    if (!completedBooking) return;
    const token = getToken();
    if (!token) {
      setPrintErr("Not logged in.");
      return;
    }
    setPrintErr(null);
    try {
      const res = await fetch(
        apiUrl(`/api/v1/transport/bookings/${completedBooking.id}/ticket/print`),
        { headers: { Authorization: `Bearer ${token}` } }
      );
      if (!res.ok) {
        const text = await res.text();
        throw new ApiError(text || res.statusText, res.status);
      }
      const html = await res.text();
      const w = window.open("", "_blank");
      if (!w) {
        setPrintErr("Pop-up blocked — allow pop-ups to print.");
        return;
      }
      w.document.open();
      w.document.write(html);
      w.document.close();
      w.focus();
      w.print();
    } catch (ex) {
      setPrintErr(ex instanceof ApiError ? ex.message : "Print failed");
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
        <h2>Choose your seats</h2>
        <p className="muted">Green = available. Tap seats to select, then complete booking below.</p>
        <SeatMap seatMap={trip.seat_map} selected={selected} onToggle={toggleSeat} />
      </section>

      {user ? (
        <section className="card book-card">
          <h2>Your booking</h2>
          <p className="muted">
            Selected seats: {seatsSorted.length ? seatsSorted.join(", ") : "—"}
            {seatsSorted.length > 0 ? (
              <>
                {" "}
                · Estimated total <strong>৳{totalBdt.toLocaleString()}</strong>
              </>
            ) : null}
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
              Email
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
              <span className="muted small">
                Used on your ticket. Defaults to your account email; add a different one if needed.
              </span>
            </label>

            {!staffCounter ? (
              <fieldset className="payment-fieldset">
                <legend className="payment-legend">Payment</legend>
                <label className="payment-option">
                  <input
                    type="radio"
                    name="pay"
                    checked={paymentChoice === "bkash"}
                    onChange={() => setPaymentChoice("bkash")}
                  />
                  <span>
                    <strong>bKash</strong> — pay in the bKash app, then confirm here. Your booking is marked{" "}
                    <strong>paid</strong> so you can print your ticket right away. (Use the merchant number from your
                    operator or receipt.)
                  </span>
                </label>
                <label className="payment-option">
                  <input
                    type="radio"
                    name="pay"
                    checked={paymentChoice === "pay_later"}
                    onChange={() => setPaymentChoice("pay_later")}
                  />
                  <span>
                    <strong>Pay later</strong> — hold seats with payment pending; pay at counter or online before
                    travel.
                  </span>
                </label>
              </fieldset>
            ) : (
              <p className="muted small payment-counter-note">
                Counter sale: payment stays <strong>pending</strong> until you confirm cash on the agent desk.
              </p>
            )}

            <p className="muted small">
              Optional: record which stops you are travelling between (names must match the route list above, in
              order). Leave blank if you only need seats on this trip.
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
              {booking ? "Booking…" : staffCounter ? "Create counter booking" : "Confirm booking"}
            </button>
          </form>
          {bookErr && <p className="error-banner">{bookErr}</p>}
          {bookOk && <p className="success-banner">{bookOk}</p>}

          {completedBooking ? (
            <div className="post-book-actions card-inner-actions">
              {completedBooking.payment_status === "paid" ? (
                <button type="button" className="btn primary" onClick={() => void onPrintTicket()}>
                  Print ticket
                </button>
              ) : null}
              <Link to="/bookings" className="btn ghost">
                My bookings
              </Link>
              {printErr ? <p className="error-banner">{printErr}</p> : null}
            </div>
          ) : null}
        </section>
      ) : (
        <section className="card muted">
          <p>
            <Link to="/login">Log in</Link> to choose seats and pay with bKash or pay later.
          </p>
        </section>
      )}
    </div>
  );
}
