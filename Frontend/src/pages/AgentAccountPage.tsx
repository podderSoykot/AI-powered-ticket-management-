import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  createCommissionPayoutRequest,
  getAgentCommissionAccount,
} from "../api/transport";
import { ApiError } from "../api/http";
import type { AgentCommissionAccountOut } from "../api/types";

export function AgentAccountPage() {
  const [data, setData] = useState<AgentCommissionAccountOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setErr(null);
    setLoading(true);
    try {
      const acc = await getAgentCommissionAccount();
      setData(acc);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not load account");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setMsg(null);
    const raw = amount.trim();
    if (!raw) {
      setErr("Enter an amount.");
      return;
    }
    setSubmitting(true);
    try {
      await createCommissionPayoutRequest({
        amount_bdt: raw,
        agent_note: note.trim() || undefined,
      });
      setMsg("Request sent to admin.");
      setAmount("");
      setNote("");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Request failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="page">
        <p className="muted">Loading…</p>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="page agent-account">
        <h1>Account · commission</h1>
        {err ? <p className="error-banner">{err}</p> : <p className="muted">Nothing to show.</p>}
      </div>
    );
  }

  return (
    <div className="page agent-account">
      <h1>Account · commission</h1>
      <p className="muted" style={{ maxWidth: "40rem", marginBottom: "1rem" }}>
        Earnings come from counter sales after you confirm cash payment. Request a payout so an admin can
        release your balance.
      </p>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}

      <div className="card commission-summary">
        <div>
          <span className="muted small">Total earned (10% on cash sales)</span>
          <p className="commission-stat">৳{data.total_earned_bdt}</p>
        </div>
        <div>
          <span className="muted small">Reserved (pending + paid out)</span>
          <p className="commission-stat">৳{data.reserved_bdt}</p>
        </div>
        <div>
          <span className="muted small">Available to request</span>
          <p className="commission-stat strong">৳{data.available_bdt}</p>
        </div>
      </div>

      <section className="card">
        <h2>Request payout from admin</h2>
        <form className="book-form" onSubmit={onSubmit}>
          <label>
            Amount (BDT)
            <input
              type="text"
              inputMode="decimal"
              autoComplete="off"
              placeholder="e.g. 500"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </label>
          <label>
            Note to admin (optional)
            <textarea
              rows={3}
              maxLength={2000}
              placeholder="e.g. Mobile banking number, preferred meeting time…"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </label>
          <button type="submit" className="btn primary" disabled={submitting}>
            {submitting ? "Sending…" : "Send request"}
          </button>
        </form>
      </section>

      <section className="card">
        <h2>Your requests</h2>
        {!data.requests.length ? (
          <p className="muted">No requests yet.</p>
        ) : (
          <ul className="payout-request-list">
            {data.requests.map((r) => (
              <li key={r.id} className="payout-request-item">
                <div className="payout-request-item__top">
                  <strong>৳{r.amount_bdt}</strong>
                  <span className={`payout-status payout-status--${r.status}`}>{r.status}</span>
                </div>
                {r.agent_note ? <p className="small">{r.agent_note}</p> : null}
                {r.admin_note ? (
                  <p className="small muted">
                    Admin: {r.admin_note}
                  </p>
                ) : null}
                <p className="muted small">
                  Submitted {new Date(r.created_at).toLocaleString()}
                  {r.resolved_at ? ` · Resolved ${new Date(r.resolved_at).toLocaleString()}` : ""}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
