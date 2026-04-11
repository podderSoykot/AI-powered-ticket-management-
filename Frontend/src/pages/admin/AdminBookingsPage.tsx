import { FormEvent, useCallback, useEffect, useState } from "react";
import { adminListBookings, adminPatchBookingPayment } from "../../api/admin";
import { ApiError } from "../../api/http";
import type { BookingAdminRow } from "../../api/types";

const PAGE = 30;

export function AdminBookingsPage() {
  const [items, setItems] = useState<BookingAdminRow[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [filter, setFilter] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [modal, setModal] = useState<BookingAdminRow | null>(null);
  const [payMethod, setPayMethod] = useState("bkash");
  const [payPending, setPayPending] = useState(false);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const res = await adminListBookings({
        limit: PAGE,
        offset,
        payment_status: filter || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load bookings");
    }
  }, [offset, filter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function submitPayment(e: FormEvent) {
    e.preventDefault();
    if (!modal) return;
    setPayPending(true);
    setErr(null);
    try {
      await adminPatchBookingPayment(modal.id, {
        payment_status: "paid",
        payment_method: payMethod,
      });
      setMsg(`Booking #${modal.id} marked paid.`);
      setModal(null);
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Update failed");
    } finally {
      setPayPending(false);
    }
  }

  return (
    <div className="page admin-page">
      <h1>Transport bookings</h1>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}
      <div className="card admin-toolbar">
        <label>
          Payment status
          <select
            value={filter}
            onChange={(e) => {
              setOffset(0);
              setFilter(e.target.value);
            }}
          >
            <option value="">All</option>
            <option value="pending">pending</option>
            <option value="paid">paid</option>
            <option value="failed">failed</option>
          </select>
        </label>
        <span className="muted small">
          {total} total · showing {items.length} from {offset + 1}
        </span>
        <div className="admin-toolbar-spacer" />
        <button
          type="button"
          className="btn ghost small"
          disabled={offset === 0}
          onClick={() => setOffset((o) => Math.max(0, o - PAGE))}
        >
          Previous
        </button>
        <button
          type="button"
          className="btn ghost small"
          disabled={offset + PAGE >= total}
          onClick={() => setOffset((o) => o + PAGE)}
        >
          Next
        </button>
      </div>
      <div className="card">
        <div className="table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Code</th>
                <th>User</th>
                <th>Route / bus</th>
                <th>Departs</th>
                <th>Amount</th>
                <th>Payment</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((b) => (
                <tr key={b.id}>
                  <td>{b.id}</td>
                  <td className="mono small">{b.ticket_code}</td>
                  <td className="small">{b.user_email}</td>
                  <td>
                    <div>{b.route_label}</div>
                    {b.segment_label ? (
                      <div className="small">
                        Segment: <span className="mono">{b.segment_label}</span>
                      </div>
                    ) : null}
                    <div className="muted small">
                      {b.bus_name} · {b.bus_number} · {b.license_number}
                    </div>
                  </td>
                  <td className="mono small">{new Date(b.departs_at).toLocaleString()}</td>
                  <td>{b.total_amount}</td>
                  <td>
                    <span className="small">{b.payment_status}</span>
                    <div className="muted small">{b.payment_method}</div>
                  </td>
                  <td>
                    {b.payment_status !== "paid" && (
                      <button
                        type="button"
                        className="btn small primary"
                        onClick={() => {
                          setModal(b);
                          setPayMethod(b.payment_method || "bkash");
                        }}
                      >
                        Mark paid
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {modal && (
        <div className="modal-backdrop" role="presentation" onClick={() => setModal(null)}>
          <div
            className="modal card"
            role="dialog"
            aria-labelledby="pay-title"
            onClick={(e) => e.stopPropagation()}
          >
            <h2 id="pay-title" className="admin-h2">
              Mark booking #{modal.id} paid
            </h2>
            <p className="muted small">
              {modal.ticket_code} · {modal.total_amount} BDT
            </p>
            <form className="stack" onSubmit={submitPayment}>
              <label>
                Payment method
                <select value={payMethod} onChange={(e) => setPayMethod(e.target.value)}>
                  <option value="bkash">bkash</option>
                  <option value="nagad">nagad</option>
                  <option value="card">card</option>
                  <option value="pay_later">pay_later</option>
                </select>
              </label>
              <div className="admin-form-actions">
                <button type="button" className="btn ghost" onClick={() => setModal(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn primary" disabled={payPending}>
                  {payPending ? "Saving…" : "Confirm paid"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
