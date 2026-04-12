import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  adminCreateRoute,
  adminDeleteRoute,
  adminListRoutes,
} from "../../api/adminTransport";
import { ApiError } from "../../api/http";
import type { RouteOut } from "../../api/types";

export function AdminRoutesPage() {
  const [rows, setRows] = useState<RouteOut[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    setErr(null);
    try {
      setRows((await adminListRoutes()).items);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load routes");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const origin = String(fd.get("origin") || "").trim();
    const destination = String(fd.get("destination") || "").trim();
    const stopsRaw = String(fd.get("stops") || "");
    const stops = stopsRaw
      .split(/[,;\n]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    setErr(null);
    setMsg(null);
    setPending(true);
    try {
      await adminCreateRoute({ origin, destination, stops });
      e.currentTarget.reset();
      setMsg("Route created.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Create failed");
    } finally {
      setPending(false);
    }
  }

  async function onDelete(id: number) {
    if (!window.confirm(`Delete route #${id}?`)) return;
    setErr(null);
    setMsg(null);
    try {
      await adminDeleteRoute(id);
      setMsg("Route deleted.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Delete failed");
    }
  }

  return (
    <div className="page admin-page">
      <h1>Routes</h1>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}
      <div className="card">
        <h2 className="admin-h2">New route</h2>
        <form className="admin-form-grid" onSubmit={onCreate}>
          <label>
            Origin
            <input name="origin" required />
          </label>
          <label>
            Destination
            <input name="destination" required />
          </label>
          <label className="span-2">
            Stops (comma-separated)
            <input name="stops" />
          </label>
          <div className="admin-form-actions">
            <button type="submit" className="btn primary" disabled={pending}>
              Create route
            </button>
          </div>
        </form>
      </div>
      <div className="card">
        <h2 className="admin-h2">All routes</h2>
        <div className="table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Origin → destination</th>
                <th>Stops</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>
                    {r.origin} → {r.destination}
                  </td>
                  <td className="muted small">{(r.stops || []).join(", ") || "—"}</td>
                  <td>
                    <button type="button" className="btn small ghost" onClick={() => onDelete(r.id)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
