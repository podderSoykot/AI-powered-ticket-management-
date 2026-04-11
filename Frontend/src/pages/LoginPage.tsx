import { FormEvent, useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/http";
import { useAuth } from "../context/AuthContext";

export function LoginPage() {
  const { login, staffLogin } = useAuth();
  const nav = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState<"passenger" | "staff">("passenger");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    const st = location.state as { staff?: boolean } | null;
    if (st?.staff) setMode("staff");
  }, [location.state]);

  function switchToStaffLogin() {
    setMode("staff");
    setErr(null);
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setPending(true);
    try {
      if (mode === "staff") {
        const me = await staffLogin(email, password);
        if (me?.role === "admin") nav("/admin");
        else if (me?.role === "agent") nav("/agent/desk");
        else nav("/");
      } else {
        await login(email, password);
        nav("/");
      }
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Login failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="page narrow card auth-card">
      <h1>Log in</h1>
      <div className="tabs">
        <button
          type="button"
          className={mode === "passenger" ? "active" : ""}
          onClick={() => setMode("passenger")}
        >
          Passenger
        </button>
        <button
          type="button"
          className={mode === "staff" ? "active" : ""}
          onClick={() => setMode("staff")}
        >
          Admin / Agent
        </button>
      </div>
      <button type="button" className="btn ghost login-as-admin-btn" onClick={switchToStaffLogin}>
        Log in as admin
      </button>
      <p className="muted small login-as-admin-hint">
        Uses staff login (admin or agent). Admins are sent to the dashboard after sign-in.
      </p>
      <form onSubmit={onSubmit} className="stack">
        <label>
          Email
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            className={err === "Invalid password" ? "input-invalid" : undefined}
            aria-invalid={err === "Invalid password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {err && <p className="error-banner">{err}</p>}
        <button type="submit" className="btn primary" disabled={pending}>
          {pending ? "Please wait…" : "Log in"}
        </button>
      </form>
      <p className="muted">
        No account? <Link to="/register">Sign up</Link> (passengers only)
      </p>
    </div>
  );
}
