import { FormEvent, useCallback, useEffect, useState } from "react";
import { adminCreateStaff, adminListUsers, adminPatchUserRole } from "../../api/admin";
import { ApiError } from "../../api/http";
import type { UserOut } from "../../api/types";

type Role = "admin" | "agent" | "customer";

export function AdminUsersPage() {
  const [rows, setRows] = useState<UserOut[]>([]);
  const [roleDraft, setRoleDraft] = useState<Record<number, Role>>({});
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [staffPending, setStaffPending] = useState(false);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const list = await adminListUsers();
      setRows(list);
      const d: Record<number, Role> = {};
      for (const u of list) d[u.id] = u.role as Role;
      setRoleDraft(d);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load users");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function saveRole(userId: number) {
    const role = roleDraft[userId];
    if (!role) return;
    setErr(null);
    setMsg(null);
    try {
      await adminPatchUserRole(userId, role);
      setMsg(`User #${userId} role updated.`);
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Role update failed");
    }
  }

  async function onCreateStaff(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const email = String(fd.get("email") || "").trim();
    const full_name = String(fd.get("full_name") || "").trim();
    const password = String(fd.get("password") || "");
    const role = (fd.get("role") as string) === "admin" ? "admin" : "agent";
    setErr(null);
    setMsg(null);
    setStaffPending(true);
    try {
      await adminCreateStaff({ email, full_name, password, role });
      e.currentTarget.reset();
      setMsg("Staff account created.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Create failed");
    } finally {
      setStaffPending(false);
    }
  }

  return (
    <div className="page admin-page">
      <h1>Users</h1>
      {err && <p className="error-banner">{err}</p>}
      {msg && <p className="success-banner">{msg}</p>}
      <div className="card">
        <h2 className="admin-h2">Create staff (admin / agent)</h2>
        <form className="admin-form-grid" onSubmit={onCreateStaff}>
          <label>
            Email
            <input name="email" type="email" required />
          </label>
          <label>
            Full name
            <input name="full_name" required minLength={2} />
          </label>
          <label>
            Password
            <input name="password" type="password" minLength={8} required />
          </label>
          <label>
            Role
            <select name="role" defaultValue="agent">
              <option value="agent">agent</option>
              <option value="admin">admin</option>
            </select>
          </label>
          <div className="admin-form-actions">
            <button type="submit" className="btn primary" disabled={staffPending}>
              Create staff
            </button>
          </div>
        </form>
      </div>
      <div className="card">
        <h2 className="admin-h2">Directory</h2>
        <div className="table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Email</th>
                <th>Name</th>
                <th>Role</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((u) => (
                <tr key={u.id}>
                  <td>{u.id}</td>
                  <td>{u.email}</td>
                  <td>{u.full_name}</td>
                  <td>
                    <select
                      value={roleDraft[u.id] ?? u.role}
                      onChange={(e) =>
                        setRoleDraft((d) => ({
                          ...d,
                          [u.id]: e.target.value as Role,
                        }))
                      }
                    >
                      <option value="customer">customer</option>
                      <option value="agent">agent</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn small primary"
                      disabled={(roleDraft[u.id] ?? u.role) === u.role}
                      onClick={() => saveRole(u.id)}
                    >
                      Save role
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
