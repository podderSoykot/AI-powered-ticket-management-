import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  adminCreateTrip,
  adminDeleteTrip,
  adminListBuses,
  adminListRoutes,
  adminListTrips,
  adminUpdateTrip,
} from "../../api/adminTransport";
import { ApiError } from "../../api/http";
import { DateCalendarField } from "../../components/DateCalendarField";
import { TimeSelectField } from "../../components/TimeSelectField";
import type { BusOut, RouteOut, TripListItem } from "../../api/types";
import {
  combineLocalDateAndTimeToIso,
  isArrivalAfterDeparture,
  splitIsoToLocalDateAndTimeSlot,
} from "../../lib/datetime";
import { useScheduleArrivalAutoFix } from "../../hooks/useScheduleArrivalAutoFix";

export function AdminTripsPage() {
  const [trips, setTrips] = useState<TripListItem[]>([]);
  const [buses, setBuses] = useState<BusOut[]>([]);
  const [routes, setRoutes] = useState<RouteOut[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const [busId, setBusId] = useState("");
  const [routeId, setRouteId] = useState("");
  const [departsDate, setDepartsDate] = useState("");
  const [departsTime, setDepartsTime] = useState("");
  const [arrivesDate, setArrivesDate] = useState("");
  const [arrivesTime, setArrivesTime] = useState("");
  const [ticketPrice, setTicketPrice] = useState("800");

  const [editTrip, setEditTrip] = useState<TripListItem | null>(null);
  const [editDepartsDate, setEditDepartsDate] = useState("");
  const [editDepartsTime, setEditDepartsTime] = useState("");
  const [editArrivesDate, setEditArrivesDate] = useState("");
  const [editArrivesTime, setEditArrivesTime] = useState("");
  const [editTicketPrice, setEditTicketPrice] = useState("");
  const [editPending, setEditPending] = useState(false);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const [t, b, r] = await Promise.all([
        adminListTrips(),
        adminListBuses(),
        adminListRoutes(),
      ]);
      setTrips(t.items);
      setBuses(b.items);
      setRoutes(r.items);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load data");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useScheduleArrivalAutoFix(
    departsDate,
    departsTime,
    arrivesDate,
    arrivesTime,
    setArrivesDate,
    setArrivesTime
  );

  useScheduleArrivalAutoFix(
    editDepartsDate,
    editDepartsTime,
    editArrivesDate,
    editArrivesTime,
    setEditArrivesDate,
    setEditArrivesTime
  );

  function resetTripForm() {
    setBusId("");
    setRouteId("");
    setDepartsDate("");
    setDepartsTime("");
    setArrivesDate("");
    setArrivesTime("");
    setTicketPrice("800");
  }

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    const bus_id = Number(busId);
    const route_id = Number(routeId);
    const departs_at = combineLocalDateAndTimeToIso(departsDate, departsTime);
    const arrives_at = combineLocalDateAndTimeToIso(arrivesDate, arrivesTime);
    const ticket_price = Number(ticketPrice);

    if (!bus_id || !route_id) {
      setErr("Select a bus and a route.");
      return;
    }
    if (!departs_at || !arrives_at) {
      setErr("Set departure and arrival date and time (time from the dropdown).");
      return;
    }
    if (!isArrivalAfterDeparture(departs_at, arrives_at)) {
      setErr(
        "Arrival must be after departure. Pick a later arrival date or time in the dropdowns."
      );
      return;
    }
    if (!Number.isFinite(ticket_price) || ticket_price < 1) {
      setErr("Ticket price must be a positive number.");
      return;
    }

    setErr(null);
    setMsg(null);
    setPending(true);
    try {
      await adminCreateTrip({ bus_id, route_id, departs_at, arrives_at, ticket_price });
      resetTripForm();
      setMsg("Trip created.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Create failed");
    } finally {
      setPending(false);
    }
  }

  async function onDelete(id: number) {
    if (!window.confirm(`Delete trip #${id}?`)) return;
    setErr(null);
    setMsg(null);
    try {
      await adminDeleteTrip(id);
      setMsg("Trip deleted.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Delete failed");
    }
  }

  function openEditTrip(t: TripListItem) {
    setErr(null);
    setMsg(null);
    setEditTrip(t);
    const dep = splitIsoToLocalDateAndTimeSlot(t.departs_at);
    const arr = splitIsoToLocalDateAndTimeSlot(t.arrives_at);
    setEditDepartsDate(dep.date);
    setEditDepartsTime(dep.time);
    setEditArrivesDate(arr.date);
    setEditArrivesTime(arr.time);
    const p = typeof t.ticket_price === "string" ? t.ticket_price : String(t.ticket_price);
    setEditTicketPrice(p);
  }

  async function onSaveEditTrip(e: FormEvent) {
    e.preventDefault();
    if (!editTrip) return;
    const departs_at = combineLocalDateAndTimeToIso(editDepartsDate, editDepartsTime);
    const arrives_at = combineLocalDateAndTimeToIso(editArrivesDate, editArrivesTime);
    if (!departs_at || !arrives_at) {
      setErr("Set departure and arrival date and time.");
      return;
    }
    if (!isArrivalAfterDeparture(departs_at, arrives_at)) {
      setErr("Arrival must be after departure.");
      return;
    }
    const ticket_price = Number(editTicketPrice);
    if (!Number.isFinite(ticket_price) || ticket_price < 1) {
      setErr("Ticket price must be a positive number.");
      return;
    }
    setErr(null);
    setMsg(null);
    setEditPending(true);
    try {
      await adminUpdateTrip(editTrip.id, { departs_at, arrives_at, ticket_price });
      setEditTrip(null);
      setMsg(`Trip #${editTrip.id} schedule updated.`);
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Update failed");
    } finally {
      setEditPending(false);
    }
  }

  return (
    <div className="page admin-page">
      <h1>Trips</h1>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}
      <div className="card">
        <h2 className="admin-h2">Schedule a trip</h2>
        <p className="muted small" style={{ marginTop: 0 }}>
          Pick <strong>departure / arrival dates</strong> (use <strong>Calendar</strong> to open the date
          picker) and <strong>times from the dropdown</strong> (15-minute steps).
        </p>
        <form className="admin-form-grid" onSubmit={onCreate}>
          <label>
            Bus
            <select value={busId} onChange={(e) => setBusId(e.target.value)} required>
              <option value="" disabled>
                Select bus
              </option>
              {buses.map((b) => (
                <option key={b.id} value={b.id}>
                  #{b.id} {b.name} ({b.bus_type}, {b.total_seats} seats)
                </option>
              ))}
            </select>
          </label>
          <label>
            Route
            <select value={routeId} onChange={(e) => setRouteId(e.target.value)} required>
              <option value="" disabled>
                Select route
              </option>
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  #{r.id} {r.origin} → {r.destination}
                </option>
              ))}
            </select>
          </label>
          <DateCalendarField label="Departure date" value={departsDate} onChange={setDepartsDate} required />
          <TimeSelectField label="Departure time" value={departsTime} onChange={setDepartsTime} required />
          <DateCalendarField
            label="Arrival date"
            value={arrivesDate}
            onChange={setArrivesDate}
            required
            min={departsDate || undefined}
          />
          <TimeSelectField label="Arrival time" value={arrivesTime} onChange={setArrivesTime} required />
          <label>
            Ticket price (BDT)
            <input
              type="number"
              min={1}
              step={1}
              value={ticketPrice}
              onChange={(e) => setTicketPrice(e.target.value)}
              required
            />
          </label>
          <div className="admin-form-actions">
            <button type="submit" className="btn primary" disabled={pending}>
              Create trip
            </button>
          </div>
        </form>
      </div>
      <div className="card">
        <h2 className="admin-h2">All trips</h2>
        <div className="table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Bus</th>
                <th>Route</th>
                <th>Departs</th>
                <th>Start</th>
                <th>Price</th>
                <th>Avail</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {trips.map((t) => (
                <tr key={t.id}>
                  <td>{t.id}</td>
                  <td>
                    <div>{t.bus_name}</div>
                    <div className="muted small mono">
                      {t.bus_number} · {t.license_number}
                    </div>
                  </td>
                  <td>
                    {t.origin} → {t.destination}
                  </td>
                  <td className="mono small">{new Date(t.departs_at).toLocaleString()}</td>
                  <td className="mono small">{t.start_time}</td>
                  <td>{t.ticket_price}</td>
                  <td>{t.available_seats}</td>
                  <td>
                    <button type="button" className="btn small ghost" onClick={() => openEditTrip(t)}>
                      Edit
                    </button>{" "}
                    <button type="button" className="btn small ghost" onClick={() => onDelete(t.id)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {editTrip && (
        <div className="modal-backdrop" role="presentation" onClick={() => setEditTrip(null)}>
          <div
            className="modal card"
            role="dialog"
            aria-labelledby="edit-trip-title"
            onClick={(e) => e.stopPropagation()}
          >
            <h2 id="edit-trip-title" className="admin-h2">
              Edit trip #{editTrip.id}
            </h2>
            <p className="muted small">
              {editTrip.bus_name} · {editTrip.origin} → {editTrip.destination}
            </p>
            <form className="stack" onSubmit={onSaveEditTrip}>
              <DateCalendarField
                label="Departure date"
                value={editDepartsDate}
                onChange={setEditDepartsDate}
                required
              />
              <TimeSelectField
                label="Departure time"
                value={editDepartsTime}
                onChange={setEditDepartsTime}
                required
              />
              <DateCalendarField
                label="Arrival date"
                value={editArrivesDate}
                onChange={setEditArrivesDate}
                required
                min={editDepartsDate || undefined}
              />
              <TimeSelectField
                label="Arrival time"
                value={editArrivesTime}
                onChange={setEditArrivesTime}
                required
              />
              <label>
                Ticket price (BDT)
                <input
                  type="number"
                  min={1}
                  step={1}
                  value={editTicketPrice}
                  onChange={(e) => setEditTicketPrice(e.target.value)}
                  required
                />
              </label>
              <div className="admin-form-actions">
                <button type="button" className="btn ghost" onClick={() => setEditTrip(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn primary" disabled={editPending}>
                  {editPending ? "Saving…" : "Save schedule"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
