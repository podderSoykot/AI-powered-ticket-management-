import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  adminCreateBusWithSchedule,
  adminDeleteBus,
  adminListBuses,
  adminListRoutes,
  adminUpdateBus,
} from "../../api/adminTransport";
import { ApiError } from "../../api/http";
import { DateCalendarField } from "../../components/DateCalendarField";
import { TimeSelectField } from "../../components/TimeSelectField";
import type { BusOut, RouteOut } from "../../api/types";
import { combineLocalDateAndTimeToIso, isArrivalAfterDeparture } from "../../lib/datetime";
import { useScheduleArrivalAutoFix } from "../../hooks/useScheduleArrivalAutoFix";

const PLACE_DEFAULTS = [
  "Dhaka",
  "Sayedabad",
  "Chittagong",
  "Khulna",
  "Jessore",
  "Joshore",
  "Jashore",
  "Magura",
  "Faridpur",
  "Madhukhali",
  "Arpara",
  "Kushtia",
  "Rajshahi",
  "Bogra",
];

export function AdminBusesPage() {
  const [rows, setRows] = useState<BusOut[]>([]);
  const [routes, setRoutes] = useState<RouteOut[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const [name, setName] = useState("");
  const [busNumber, setBusNumber] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");
  const [busType, setBusType] = useState<"ac" | "non_ac">("non_ac");
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [stops, setStops] = useState("");
  const [departsDate, setDepartsDate] = useState("");
  const [departsTime, setDepartsTime] = useState("");
  const [arrivesDate, setArrivesDate] = useState("");
  const [arrivesTime, setArrivesTime] = useState("");
  const [ticketPrice, setTicketPrice] = useState("550");
  const [routePresetId, setRoutePresetId] = useState("");
  const [namePreset, setNamePreset] = useState("");

  const [editBus, setEditBus] = useState<BusOut | null>(null);
  const [editName, setEditName] = useState("");
  const [editBusNumber, setEditBusNumber] = useState("");
  const [editLicenseNumber, setEditLicenseNumber] = useState("");
  const [editBusType, setEditBusType] = useState<"ac" | "non_ac">("non_ac");
  const [editPending, setEditPending] = useState(false);

  const listId = "admin-bus-place-suggestions";

  const uniqueBusNames = useMemo(
    () => [...new Set(rows.map((b) => b.name).filter(Boolean))].sort((a, b) => a.localeCompare(b)),
    [rows]
  );

  const placeSuggestions = useMemo(() => {
    const s = new Set<string>();
    for (const p of PLACE_DEFAULTS) s.add(p);
    for (const r of routes) {
      s.add(r.origin.trim());
      s.add(r.destination.trim());
      for (const x of r.stops || []) {
        if (x?.trim()) s.add(x.trim());
      }
    }
    return [...s].sort((a, b) => a.localeCompare(b));
  }, [routes]);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const [b, rt] = await Promise.all([adminListBuses(), adminListRoutes()]);
      setRows(b.items);
      setRoutes(rt.items);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load buses");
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

  function applyRoutePreset(id: string) {
    setRoutePresetId(id);
    if (!id) return;
    const r = routes.find((x) => String(x.id) === id);
    if (!r) return;
    setOrigin(r.origin);
    setDestination(r.destination);
    setStops((r.stops || []).join(", "));
  }

  function applyNamePreset(value: string) {
    setNamePreset(value);
    if (value) setName(value);
  }

  function resetCreateForm() {
    setName("");
    setBusNumber("");
    setLicenseNumber("");
    setBusType("non_ac");
    setOrigin("");
    setDestination("");
    setStops("");
    setDepartsDate("");
    setDepartsTime("");
    setArrivesDate("");
    setArrivesTime("");
    setTicketPrice("550");
    setRoutePresetId("");
    setNamePreset("");
  }

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    const stopsArr = stops
      .split(/[,;\n]+/)
      .map((x) => x.trim())
      .filter(Boolean);
    const departs_at = combineLocalDateAndTimeToIso(departsDate, departsTime);
    const arrives_at = combineLocalDateAndTimeToIso(arrivesDate, arrivesTime);
    if (!name.trim() || !busNumber.trim() || !licenseNumber.trim()) {
      setErr("Name, bus number, and licence number are required.");
      return;
    }
    if (!origin.trim() || !destination.trim()) {
      setErr("Origin and destination are required.");
      return;
    }
    if (!departs_at || !arrives_at) {
      setErr("Set both date and time for departure and arrival.");
      return;
    }
    if (!isArrivalAfterDeparture(departs_at, arrives_at)) {
      setErr(
        "Arrival must be after departure. Choose a later arrival date or a later time in the arrival dropdown (your arrival was before the departure instant)."
      );
      return;
    }
    const ticket_price = Number(ticketPrice);
    if (!Number.isFinite(ticket_price) || ticket_price < 1) {
      setErr("Ticket price must be a positive number.");
      return;
    }
    setErr(null);
    setMsg(null);
    setPending(true);
    try {
      await adminCreateBusWithSchedule({
        name: name.trim(),
        bus_number: busNumber.trim(),
        license_number: licenseNumber.trim(),
        bus_type: busType,
        origin: origin.trim(),
        destination: destination.trim(),
        stops: stopsArr,
        departs_at,
        arrives_at,
        ticket_price,
      });
      resetCreateForm();
      setMsg("Bus, route, and first trip created.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Create failed");
    } finally {
      setPending(false);
    }
  }

  async function onDelete(id: number) {
    if (!window.confirm(`Delete bus #${id}? Fails if trips still use it.`)) return;
    setErr(null);
    setMsg(null);
    try {
      await adminDeleteBus(id);
      setMsg("Bus deleted.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Delete failed");
    }
  }

  function openEdit(b: BusOut) {
    setErr(null);
    setMsg(null);
    setEditBus(b);
    setEditName(b.name);
    setEditBusNumber(b.bus_number);
    setEditLicenseNumber(b.license_number);
    setEditBusType(b.bus_type === "ac" ? "ac" : "non_ac");
  }

  async function onSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editBus) return;
    if (!editName.trim() || !editBusNumber.trim() || !editLicenseNumber.trim()) {
      setErr("Name, bus number, and licence number are required.");
      return;
    }
    setErr(null);
    setMsg(null);
    setEditPending(true);
    try {
      await adminUpdateBus(editBus.id, {
        name: editName.trim(),
        bus_number: editBusNumber.trim(),
        license_number: editLicenseNumber.trim(),
        bus_type: editBusType,
      });
      setEditBus(null);
      setMsg(`Bus #${editBus.id} updated.`);
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Update failed");
    } finally {
      setEditPending(false);
    }
  }

  return (
    <div className="page admin-page">
      <h1>Buses</h1>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}
      <datalist id={listId}>
        {placeSuggestions.map((p) => (
          <option key={p} value={p} />
        ))}
      </datalist>
      <div className="card">
        <h2 className="admin-h2">Create bus + route + first trip</h2>
        <p className="muted small" style={{ marginTop: 0 }}>
          Use the <strong>route preset</strong> or <strong>fleet name</strong> dropdowns to fill fields,
          or type freely. Origin / destination also offer suggestions from the list as you type.{" "}
          <strong>Date</strong> uses the browser calendar (<strong>Calendar</strong> opens it).{" "}
          <strong>Time</strong> is chosen from the dropdown (15-minute steps).
        </p>
        <form className="admin-form-grid" onSubmit={onCreate}>
          <label className="span-2">
            Route preset
            <select
              value={routePresetId}
              onChange={(e) => applyRoutePreset(e.target.value)}
            >
              <option value="">Custom — enter origin / destination below</option>
              {routes.map((r) => (
                <option key={r.id} value={String(r.id)}>
                  #{r.id} {r.origin} → {r.destination}
                  {(r.stops || []).length ? ` — ${(r.stops || []).join(", ")}` : ""}
                </option>
              ))}
            </select>
          </label>
          <label className="span-2">
            Bus name from fleet
            <select value={namePreset} onChange={(e) => applyNamePreset(e.target.value)}>
              <option value="">Custom — type a new name below</option>
              {uniqueBusNames.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <label>
            Name
            <input
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                setNamePreset("");
              }}
              required
            />
          </label>
          <label>
            Type
            <select
              value={busType}
              onChange={(e) => setBusType(e.target.value as "ac" | "non_ac")}
            >
              <option value="ac">AC (28 seats)</option>
              <option value="non_ac">Non-AC (40 seats)</option>
            </select>
          </label>
          <label>
            Bus number
            <input
              value={busNumber}
              onChange={(e) => setBusNumber(e.target.value)}
              placeholder="e.g. GL-1024"
              required
            />
          </label>
          <label>
            Licence number
            <input
              value={licenseNumber}
              onChange={(e) => setLicenseNumber(e.target.value)}
              placeholder="Official plate"
              required
            />
          </label>
          <label>
            Origin
            <input
              list={listId}
              value={origin}
              onChange={(e) => {
                setOrigin(e.target.value);
                setRoutePresetId("");
              }}
              required
            />
          </label>
          <label>
            Destination
            <input
              list={listId}
              value={destination}
              onChange={(e) => {
                setDestination(e.target.value);
                setRoutePresetId("");
              }}
              required
            />
          </label>
          <label className="span-2">
            Stops (comma-separated)
            <textarea
              value={stops}
              onChange={(e) => {
                setStops(e.target.value);
                setRoutePresetId("");
              }}
              placeholder="Faridpur, Madhukhali, Magura, Arpara"
              rows={2}
            />
          </label>
          <DateCalendarField
            label="Departure date"
            value={departsDate}
            onChange={setDepartsDate}
            required
          />
          <TimeSelectField
            label="Departure time"
            value={departsTime}
            onChange={setDepartsTime}
            required
          />
          <DateCalendarField
            label="Arrival date"
            value={arrivesDate}
            onChange={setArrivesDate}
            required
            min={departsDate || undefined}
          />
          <TimeSelectField
            label="Arrival time"
            value={arrivesTime}
            onChange={setArrivesTime}
            required
          />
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
              Create
            </button>
          </div>
        </form>
      </div>
      <div className="card">
        <h2 className="admin-h2">All buses</h2>
        <div className="table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Bus #</th>
                <th>Licence</th>
                <th>Type</th>
                <th>Seats</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((b) => (
                <tr key={b.id}>
                  <td>{b.id}</td>
                  <td>{b.name}</td>
                  <td className="mono small">{b.bus_number}</td>
                  <td className="mono small">{b.license_number}</td>
                  <td>{b.bus_type}</td>
                  <td>{b.total_seats}</td>
                  <td>
                    <button type="button" className="btn small ghost" onClick={() => openEdit(b)}>
                      Edit
                    </button>{" "}
                    <button type="button" className="btn small ghost" onClick={() => onDelete(b.id)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {editBus && (
        <div className="modal-backdrop" role="presentation" onClick={() => setEditBus(null)}>
          <div
            className="modal card"
            role="dialog"
            aria-labelledby="edit-bus-title"
            onClick={(e) => e.stopPropagation()}
          >
            <h2 id="edit-bus-title" className="admin-h2">
              Edit bus #{editBus.id}
            </h2>
            <p className="muted small">
              Updates name, fleet number, licence plate, and AC / non-AC (seat count follows type). Changing
              type is blocked by the API while any trip still references this bus.
            </p>
            <form className="stack" onSubmit={onSaveEdit}>
              <label>
                Name
                <input value={editName} onChange={(e) => setEditName(e.target.value)} required />
              </label>
              <label>
                Bus number
                <input value={editBusNumber} onChange={(e) => setEditBusNumber(e.target.value)} required />
              </label>
              <label>
                Licence number
                <input value={editLicenseNumber} onChange={(e) => setEditLicenseNumber(e.target.value)} required />
              </label>
              <label>
                Type
                <select
                  value={editBusType}
                  onChange={(e) => setEditBusType(e.target.value as "ac" | "non_ac")}
                >
                  <option value="ac">AC (28 seats)</option>
                  <option value="non_ac">Non-AC (40 seats)</option>
                </select>
              </label>
              <div className="admin-form-actions">
                <button type="button" className="btn ghost" onClick={() => setEditBus(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn primary" disabled={editPending}>
                  {editPending ? "Saving…" : "Save changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
