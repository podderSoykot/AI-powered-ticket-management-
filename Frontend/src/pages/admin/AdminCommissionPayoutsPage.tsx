import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  adminListCommissionPayoutRequests,
  adminResolveCommissionPayoutRequest,
} from "../../api/admin";
import { ApiError } from "../../api/http";
import type { AdminCommissionPayoutRequestRow } from "../../api/types";

export function AdminCommissionPayoutsPage() {
  const [items, setItems] = useState<AdminCommissionPayoutRequestRow[]>([]);
  const [filter, setFilter] = useState<"" | "pending" | "paid" | "rejected">("");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [modal, setModal] = useState<{
    row: AdminCommissionPayoutRequestRow;
    status: "paid" | "rejected";
  } | null>(null);
  const [adminNote, setAdminNote] = useState("");

  const load = useCallback(async () => {
    setErr(null);
    try {
      const list = await adminListCommissionPayoutRequests(filter || undefined);
      setItems(list);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load requests");
    }
  }, [filter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function submitResolve(e: FormEvent) {
    e.preventDefault();
    if (!modal) return;
    setBusyId(modal.row.id);
    setErr(null);
    setMsg(null);
    try {
      await adminResolveCommissionPayoutRequest(modal.row.id, {
        status: modal.status,
        admin_note: adminNote.trim() || undefined,
      });
      setMsg(`Request #${modal.row.id} marked ${modal.status}.`);
      setModal(null);
      setAdminNote("");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Update failed");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="page admin-page">
      <h1>Commission payout requests</h1>
      <p className="muted">
        Agents earn 10% when they confirm a cash counter sale. Here they ask you to hand over their available
        balance.
      </p>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}

      <div className="card admin-toolbar">
        <label>
          Status
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value as typeof filter)}
          >
            <option value="">All</option>
            <option value="pending">pending</option>
            <option value="paid">paid</option>
            <option value="rejected">rejected</option>
          </select>
        </label>
      </div>

      {items.length === 0 ? (
        <p className="muted">No requests.</p>
      ) : (
        <div className="card table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Agent</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Note</th>
                <th>Created</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>
                    <div>{r.agent_full_name}</div>
                    <div className="muted small">{r.agent_email}</div>
                  </td>
                  <td>৳{r.amount_bdt}</td>
                  <td>
                    <span className={`payout-status payout-status--${r.status}`}>{r.status}</span>
                  </td>
                  <td className="small">
                    {r.agent_note || "—"}
                    {r.admin_note ? (
                      <div className="muted">Admin: {r.admin_note}</div>
                    ) : null}
                  </td>
                  <td className="small muted">{new Date(r.created_at).toLocaleString()}</td>
                  <td>
                    {r.status === "pending" ? (
                      <div className="admin-form-actions" style={{ flexWrap: "wrap", gap: "0.35rem" }}>
                        <button
                          type="button"
                          className="btn small primary"
                          disabled={busyId !== null}
                          onClick={() => {
                            setAdminNote("");
                            setModal({ row: r, status: "paid" });
                          }}
                        >
                          Paid
                        </button>
                        <button
                          type="button"
                          className="btn small ghost"
                          disabled={busyId !== null}
                          onClick={() => {
                            setAdminNote("");
                            setModal({ row: r, status: "rejected" });
                          }}
                        >
                          Reject
                        </button>
                      </div>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modal ? (
        <div className="modal-backdrop" role="presentation" onClick={() => setModal(null)}>
          <div
            className="modal card"
            role="dialog"
            aria-modal="true"
            onClick={(e) => e.stopPropagation()}
          >
            <h2>
              {modal.status === "paid" ? "Mark as paid" : "Reject request"} · #{modal.row.id}
            </h2>
            <p className="muted small">
              {modal.row.agent_full_name} · ৳{modal.row.amount_bdt}
            </p>
            <form onSubmit={submitResolve} className="stack-form">
              <label>
                Admin note (optional)
                <textarea
                  rows={3}
                  value={adminNote}
                  onChange={(e) => setAdminNote(e.target.value)}
                  placeholder={
                    modal.status === "paid"
                      ? "e.g. Paid cash at counter, 3pm"
                      : "Reason for rejection"
                  }
                />
              </label>
              <div className="admin-form-actions">
                <button type="button" className="btn ghost" onClick={() => setModal(null)}>
                  Cancel
                </button>
                <button
                  type="submit"
                  className={modal.status === "paid" ? "btn primary" : "btn danger"}
                  disabled={busyId !== null}
                >
                  {busyId !== null ? "Saving…" : `Confirm ${modal.status}`}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </div>
  );
}
