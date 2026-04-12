import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listMyBookings } from "../api/transport";
import { ApiError, getToken } from "../api/http";
import { apiUrl } from "../config";
import type { BookingMeOut } from "../api/types";
import { useAuth } from "../context/AuthContext";

export function BookingsPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<BookingMeOut[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [printErr, setPrintErr] = useState<string | null>(null);
  const [printingId, setPrintingId] = useState<number | null>(null);

  async function onPrintTicket(bookingId: number) {
    const token = getToken();
    if (!token) {
      setPrintErr("Not logged in.");
      return;
    }
    setPrintErr(null);
    setPrintingId(bookingId);
    try {
      const res = await fetch(
        apiUrl(`/api/v1/transport/bookings/${bookingId}/ticket/print`),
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
    } finally {
      setPrintingId(null);
    }
  }

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    (async () => {
      try {
        const list = await listMyBookings();
        if (!cancelled) setRows(list);
      } catch (e) {
        if (!cancelled)
          setErr(e instanceof ApiError ? e.message : "Could not load bookings");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (!user) {
    return (
      <p className="muted">
        <Link to="/login">Log in</Link> to see your bookings.
      </p>
    );
  }

  if (err) return <p className="error-banner">{err}</p>;
  if (!rows) return <p className="muted">Loading…</p>;

  return (
    <div className="page">
      <h1>My bookings</h1>
      {printErr ? <p className="error-banner">{printErr}</p> : null}
      {rows.length === 0 ? (
        <p className="muted">No bookings yet.</p>
      ) : (
        <ul className="card booking-list">
          {rows.map((b) => (
            <li key={b.id} className="booking-item booking-item--detail">
              <div className="booking-item__header">
                <strong>Ticket {b.ticket_code}</strong>
                <span className="muted">
                  {" "}
                  · ৳{b.total_amount} · {b.payment_status}
                </span>
              </div>
              <dl className="booking-item__grid">
                <div>
                  <dt>Customer</dt>
                  <dd>{b.customer_name || "—"}</dd>
                </div>
                <div>
                  <dt>Phone</dt>
                  <dd>{b.customer_phone || "—"}</dd>
                </div>
                <div>
                  <dt>Date</dt>
                  <dd>{b.travel_date}</dd>
                </div>
                <div>
                  <dt>Time</dt>
                  <dd>{b.start_time}</dd>
                </div>
                <div className="booking-item__span2">
                  <dt>Route</dt>
                  <dd>{b.route_label}</dd>
                </div>
                <div>
                  <dt>Course / bus no.</dt>
                  <dd>
                    {b.bus_number}
                    {b.bus_name ? (
                      <span className="muted small"> · {b.bus_name}</span>
                    ) : null}
                  </dd>
                </div>
                <div>
                  <dt>Seats</dt>
                  <dd>{b.lines.map((l) => l.seat_number).join(", ")}</dd>
                </div>
                {b.boarding_stop && b.alight_stop ? (
                  <div className="booking-item__span2">
                    <dt>Board → alight</dt>
                    <dd>
                      <span className="strong">{b.boarding_stop}</span> →{" "}
                      <span className="strong">{b.alight_stop}</span>
                    </dd>
                  </div>
                ) : null}
              </dl>
              <div className="booking-item__footer booking-item__footer--actions">
                <span className="muted small">
                  Booked {new Date(b.created_at).toLocaleString()}
                </span>
                {b.payment_status === "paid" ? (
                  <button
                    type="button"
                    className="btn ghost small"
                    disabled={printingId === b.id}
                    onClick={() => void onPrintTicket(b.id)}
                  >
                    {printingId === b.id ? "Opening…" : "Print ticket"}
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
