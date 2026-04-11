import { FormEvent, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { confirmAgentCashBooking, createBooking, getTrip, searchTrips } from "../api/transport";
import { ApiError, getToken } from "../api/http";
import { apiUrl } from "../config";
import { SeatMap } from "../components/SeatMap";
import { TripSearchForm } from "../components/TripSearchForm";
import { localDateInputValue } from "../lib/dateLocal";
import type { AgentCashConfirmOut, BookingOut, TripDetailOut, TripListItem } from "../api/types";

const MAX_AGENT_SEATS = 5;

export function AgentDeskPage() {
  const [from, setFrom] = useState("Dhaka");
  const [to, setTo] = useState("Jessore");
  const [date, setDate] = useState(() => localDateInputValue());
  const [searchBusy, setSearchBusy] = useState(false);
  const [results, setResults] = useState<TripListItem[] | null>(null);
  const [trip, setTrip] = useState<TripDetailOut | null>(null);
  const [loadErr, setLoadErr] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [pending, setPending] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [lastBooking, setLastBooking] = useState<BookingOut | null>(null);
  const [lastConfirm, setLastConfirm] = useState<AgentCashConfirmOut | null>(null);

  const seatsSorted = useMemo(() => Array.from(selected).sort((a, b) => a - b), [selected]);

  async function onSearch(e: FormEvent) {
    e.preventDefault();
    setLoadErr(null);
    setResults(null);
    setTrip(null);
    setLastBooking(null);
    setLastConfirm(null);
    setSearchBusy(true);
    try {
      const trips = await searchTrips(from.trim(), to.trim(), date.trim());
      setResults(trips);
    } catch (ex) {
      setLoadErr(ex instanceof ApiError ? ex.message : "Search failed");
    } finally {
      setSearchBusy(false);
    }
  }

  async function pickTrip(id: number) {
    setLoadErr(null);
    setTrip(null);
    setSelected(new Set());
    setLastBooking(null);
    setLastConfirm(null);
    try {
      const t = await getTrip(id);
      setTrip(t);
    } catch (ex) {
      setLoadErr(ex instanceof ApiError ? ex.message : "Could not load trip");
    }
  }

  function toggleSeat(n: number) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(n)) next.delete(n);
      else {
        if (next.size >= MAX_AGENT_SEATS) return prev;
        next.add(n);
      }
      return next;
    });
  }

  async function onSell(e: FormEvent) {
    e.preventDefault();
    if (!trip || seatsSorted.length === 0) return;
    const nm = name.trim();
    const ph = phone.trim();
    const em = email.trim();
    if (!nm || nm.length < 2) {
      setErr("Enter the passenger's full name (at least 2 characters).");
      return;
    }
    if (!ph || ph.length < 10) {
      setErr("Enter a valid mobile number (at least 10 digits).");
      return;
    }
    if (!em || !em.includes("@")) {
      setErr("Enter the passenger's Gmail / email address.");
      return;
    }
    if (seatsSorted.length > MAX_AGENT_SEATS) {
      setErr(`Select at most ${MAX_AGENT_SEATS} seats.`);
      return;
    }
    setErr(null);
    setMsg(null);
    setPending(true);
    try {
      const idem = crypto.randomUUID?.() ?? String(Date.now());
      const out = await createBooking(
        {
          trip_id: trip.id,
          walk_in_buyer: { full_name: nm, phone: ph, email: em },
          passengers: seatsSorted.map((seat_number) => ({
            seat_number,
            passenger_name: nm,
            passenger_phone: ph,
            passenger_email: em,
          })),
        },
        idem
      );
      setLastBooking(out);
      setLastConfirm(null);
      setMsg(`Sale created (pending cash). Booking #${out.id} · ${out.ticket_code.slice(0, 8)}…`);
      setSelected(new Set());
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Booking failed");
    } finally {
      setPending(false);
    }
  }

  async function onConfirmCash() {
    if (!lastBooking) return;
    setErr(null);
    setMsg(null);
    setPending(true);
    try {
      const out = await confirmAgentCashBooking(lastBooking.id);
      setLastConfirm(out);
      setLastBooking((b) =>
        b
          ? {
              ...b,
              payment_method: out.ticket.payment_method,
              payment_status: out.ticket.payment_status,
              agent_commission_bdt: String(out.agent_commission_bdt),
            }
          : null
      );
      setMsg(
        `Cash recorded. Your commission: ৳${out.agent_commission_bdt} (10% of sale). You can print the ticket.`
      );
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Confirm failed");
    } finally {
      setPending(false);
    }
  }

  async function onPrint() {
    if (!lastBooking) return;
    const token = getToken();
    if (!token) {
      setErr("Not logged in.");
      return;
    }
    setErr(null);
    try {
      const res = await fetch(apiUrl(`/api/v1/transport/bookings/${lastBooking.id}/ticket/print`), {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        const text = await res.text();
        throw new ApiError(text || res.statusText, res.status);
      }
      const html = await res.text();
      const w = window.open("", "_blank");
      if (!w) {
        setErr("Pop-up blocked — allow pop-ups to print.");
        return;
      }
      w.document.open();
      w.document.write(html);
      w.document.close();
      w.focus();
      w.print();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Print failed");
    }
  }

  return (
    <div className="page agent-desk">
      <nav className="crumbs">
        <Link to="/">Search</Link> / Agent desk
      </nav>
      <h1>Agent desk</h1>
      <p className="muted">
        Sell up to <strong>{MAX_AGENT_SEATS}</strong> seats per booking using the passenger&apos;s{" "}
        <strong>name</strong>, <strong>phone</strong>, and <strong>Gmail</strong> (a customer account is created or
        matched by email). Payment starts as pending; after you collect cash, confirm to mark paid and earn{" "}
        <strong>10%</strong> commission. Then print the ticket for the passenger.
      </p>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}

      <section className="card agent-search-card">
        <h2>Find a trip</h2>
        <TripSearchForm
          from={from}
          to={to}
          date={date}
          onFromChange={setFrom}
          onToChange={setTo}
          onDateChange={setDate}
          onSubmit={onSearch}
          loading={searchBusy}
          submitLabel="Search trips"
        />
        {loadErr && <p className="error-banner">{loadErr}</p>}
        {results && (
          <div className="agent-trip-pick-grid">
            {results.length === 0 ? (
              <p className="muted">No trips for this route and date.</p>
            ) : (
              results.map((t) => (
                <div key={t.id} className="agent-trip-pick">
                  <div>
                    <strong>{t.bus_name}</strong>
                    <p className="muted small">{(t.path ?? []).join(" → ")}</p>
                    <p className="small">
                      ৳{t.ticket_price} · {t.available_seats} seats ·{" "}
                      {new Date(t.departs_at).toLocaleString(undefined, {
                        dateStyle: "short",
                        timeStyle: "short",
                      })}
                    </p>
                  </div>
                  <button type="button" className="btn small primary" onClick={() => pickTrip(t.id)}>
                    Select trip
                  </button>
                </div>
              ))
            )}
          </div>
        )}
      </section>

      {trip && (
        <section className="card">
          <h2>Trip #{trip.id}</h2>
          <p className="route-line">
            {(trip.path?.length ? trip.path.join(" → ") : `${trip.origin} → ${trip.destination}`) || "—"}
          </p>
          <p className="muted small">
            ৳{trip.ticket_price} / seat · {trip.available_seats} seats left · max {MAX_AGENT_SEATS} seats per agent
            sale
          </p>
          <SeatMap seatMap={trip.seat_map} selected={selected} onToggle={toggleSeat} />
          <form className="book-form stack" style={{ marginTop: "1rem" }} onSubmit={onSell}>
            <label>
              Passenger full name
              <input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} />
            </label>
            <label>
              Mobile number
              <input value={phone} onChange={(e) => setPhone(e.target.value)} required minLength={10} />
            </label>
            <label>
              Gmail / email
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </label>
            <p className="muted small">Selected: {seatsSorted.length ? seatsSorted.join(", ") : "—"}</p>
            <button
              type="submit"
              className="btn primary"
              disabled={pending || seatsSorted.length === 0}
            >
              {pending ? "Saving…" : "Create pending sale"}
            </button>
          </form>
        </section>
      )}

      {lastBooking && (
        <section className="card">
          <h2>Last sale</h2>
          <p>
            Booking <strong>#{lastBooking.id}</strong> · {lastBooking.payment_status} ·{" "}
            {lastBooking.payment_method} · ৳{lastBooking.total_amount}
          </p>
          {lastBooking.payment_status === "pending" && (
            <button type="button" className="btn primary" disabled={pending} onClick={() => void onConfirmCash()}>
              Confirm cash payment
            </button>
          )}
          {lastBooking.payment_status === "paid" && (
            <button type="button" className="btn ghost" onClick={() => void onPrint()}>
              Print ticket
            </button>
          )}
          {lastConfirm && (
            <p className="muted small">
              Commission on this sale: ৳{lastConfirm.agent_commission_bdt} (10% of ৳
              {lastConfirm.ticket.total_amount})
            </p>
          )}
        </section>
      )}
    </div>
  );
}
