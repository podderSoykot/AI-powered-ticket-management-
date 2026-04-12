import { ChangeEvent, FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  adminCreateStaff,
  adminDeleteUser,
  adminListUsers,
  adminPatchUserRole,
  adminUpdateUser,
  adminUploadAgentPhoto,
} from "../../api/admin";
import { ApiError } from "../../api/http";
import { apiUrl } from "../../config";
import { useAuth } from "../../context/AuthContext";
import type { AgentProfileOut, UserAdminUpdatePayload, UserOut } from "../../api/types";

function agentPhotoSrc(url: string): string {
  if (url.startsWith("http://") || url.startsWith("https://")) return url;
  const path = url.startsWith("/") ? url : `/${url}`;
  return apiUrl(path);
}

function initialsFromName(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    const a = parts[0][0] ?? "";
    const b = parts[parts.length - 1][0] ?? "";
    return (a + b).toUpperCase() || "?";
  }
  const t = parts[0] ?? "?";
  return t.slice(0, 2).toUpperCase();
}

type Role = "admin" | "agent" | "customer";

function roleOptionsForUser(current: Role): Role[] {
  if (current === "customer") return ["customer", "admin"];
  return ["customer", "agent", "admin"];
}

export function AdminUsersPage() {
  const { user: currentUser } = useAuth();
  const [rows, setRows] = useState<UserOut[]>([]);
  const [roleDraft, setRoleDraft] = useState<Record<number, Role>>({});
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [staffPending, setStaffPending] = useState(false);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const agentPhotoInputRef = useRef<HTMLInputElement>(null);

  const [editingUser, setEditingUser] = useState<UserOut | null>(null);
  const [editPending, setEditPending] = useState(false);
  const [editEmail, setEditEmail] = useState("");
  const [editFullName, setEditFullName] = useState("");
  const [editPassword, setEditPassword] = useState("");
  const [editNationalId, setEditNationalId] = useState("");
  const [editDob, setEditDob] = useState("");
  const [editVoterId, setEditVoterId] = useState("");
  const [editArea, setEditArea] = useState("");
  const [editThana, setEditThana] = useState("");
  const [editPostOffice, setEditPostOffice] = useState("");
  const [editMobile, setEditMobile] = useState("");
  const [agentEditPreview, setAgentEditPreview] = useState<string | null>(null);
  const agentEditPhotoRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const page = await adminListUsers();
      const list = page.items;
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

  useEffect(() => {
    return () => {
      if (photoPreview) URL.revokeObjectURL(photoPreview);
    };
  }, [photoPreview]);

  useEffect(() => {
    return () => {
      if (agentEditPreview) URL.revokeObjectURL(agentEditPreview);
    };
  }, [agentEditPreview]);

  useEffect(() => {
    if (!editingUser) return;
    setEditEmail(editingUser.email);
    setEditFullName(editingUser.full_name);
    setEditPassword("");
    const p = editingUser.agent_profile;
    if (p) {
      setEditNationalId(p.national_id);
      setEditDob(p.date_of_birth.length >= 10 ? p.date_of_birth.slice(0, 10) : p.date_of_birth);
      setEditVoterId(p.voter_id);
      setEditArea(p.area);
      setEditThana(p.thana);
      setEditPostOffice(p.post_office);
      setEditMobile(p.mobile_number);
    } else {
      setEditNationalId("");
      setEditDob("");
      setEditVoterId("");
      setEditArea("");
      setEditThana("");
      setEditPostOffice("");
      setEditMobile("");
    }
    if (agentEditPhotoRef.current) agentEditPhotoRef.current.value = "";
    setAgentEditPreview((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });
  }, [editingUser]);

  function onAgentPhotoChange(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    setPhotoPreview((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return f ? URL.createObjectURL(f) : null;
    });
  }

  function onAgentEditPhotoChange(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    setAgentEditPreview((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return f ? URL.createObjectURL(f) : null;
    });
  }

  async function submitEdit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!editingUser) return;
    setErr(null);
    setMsg(null);
    setEditPending(true);
    try {
      const payload: UserAdminUpdatePayload = {};
      if (editEmail.trim() !== editingUser.email) payload.email = editEmail.trim();
      if (editFullName.trim() !== editingUser.full_name) payload.full_name = editFullName.trim();
      if (editPassword.trim()) payload.password = editPassword.trim();

      if (editingUser.role === "agent" && editingUser.agent_profile) {
        const prev = editingUser.agent_profile;
        const ap: Partial<AgentProfileOut> = {};
        if (editNationalId.trim() !== prev.national_id) ap.national_id = editNationalId.trim();
        if (editDob !== prev.date_of_birth.slice(0, 10)) ap.date_of_birth = editDob;
        if (editVoterId.trim() !== prev.voter_id) ap.voter_id = editVoterId.trim();
        if (editArea.trim() !== prev.area) ap.area = editArea.trim();
        if (editThana.trim() !== prev.thana) ap.thana = editThana.trim();
        if (editPostOffice.trim() !== prev.post_office) ap.post_office = editPostOffice.trim();
        if (editMobile.trim() !== prev.mobile_number) ap.mobile_number = editMobile.trim();
        const file = agentEditPhotoRef.current?.files?.[0];
        if (file) {
          const { profile_image_url } = await adminUploadAgentPhoto(file);
          ap.profile_image_url = profile_image_url;
        }
        if (Object.keys(ap).length) payload.agent_profile = ap;
      }

      if (Object.keys(payload).length === 0) {
        setErr("No changes to save.");
        return;
      }

      await adminUpdateUser(editingUser.id, payload);
      setEditingUser(null);
      setMsg(`User #${editingUser.id} updated.`);
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Update failed");
    } finally {
      setEditPending(false);
    }
  }

  async function deleteUser(u: UserOut) {
    if (u.id === currentUser?.id) return;
    if (
      !window.confirm(
        `Delete user #${u.id} (${u.email})? This cannot be undone. Accounts with bookings or tickets cannot be deleted.`
      )
    ) {
      return;
    }
    setErr(null);
    setMsg(null);
    try {
      await adminDeleteUser(u.id);
      setMsg(`User #${u.id} deleted.`);
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Delete failed");
    }
  }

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

  async function onCreateAdmin(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const email = String(fd.get("email") || "").trim();
    const full_name = String(fd.get("full_name") || "").trim();
    const password = String(fd.get("password") || "");
    setErr(null);
    setMsg(null);
    setStaffPending(true);
    try {
      await adminCreateStaff({ email, full_name, password, role: "admin" });
      e.currentTarget.reset();
      setMsg("Admin account created.");
      await load();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Create failed");
    } finally {
      setStaffPending(false);
    }
  }

  async function onCreateAgent(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const file = agentPhotoInputRef.current?.files?.[0];
    if (!file) {
      setErr("Choose a profile photo from this device (JPEG, PNG, or WebP, max 2 MB).");
      return;
    }
    const fd = new FormData(e.currentTarget);
    const email = String(fd.get("email") || "").trim();
    const full_name = String(fd.get("full_name") || "").trim();
    const password = String(fd.get("password") || "");
    const national_id = String(fd.get("national_id") || "").trim();
    const date_of_birth = String(fd.get("date_of_birth") || "").trim();
    const voter_id = String(fd.get("voter_id") || "").trim();
    const area = String(fd.get("area") || "").trim();
    const thana = String(fd.get("thana") || "").trim();
    const post_office = String(fd.get("post_office") || "").trim();
    const mobile_number = String(fd.get("mobile_number") || "").trim();
    setErr(null);
    setMsg(null);
    setStaffPending(true);
    try {
      const { profile_image_url } = await adminUploadAgentPhoto(file);
      await adminCreateStaff({
        email,
        full_name,
        password,
        role: "agent",
        agent_profile: {
          profile_image_url,
          national_id,
          date_of_birth,
          voter_id,
          area,
          thana,
          post_office,
          mobile_number,
        },
      });
      e.currentTarget.reset();
      if (agentPhotoInputRef.current) agentPhotoInputRef.current.value = "";
      setPhotoPreview((prev) => {
        if (prev) URL.revokeObjectURL(prev);
        return null;
      });
      setMsg("Agent account created (staff login enabled).");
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
        <h2 className="admin-h2">Create admin</h2>
        <p className="muted small">
          Admin accounts have full back-office access. Use a strong password.
        </p>
        <form className="admin-form-grid" onSubmit={onCreateAdmin}>
          <label>
            Gmail / email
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
          <div className="admin-form-actions">
            <button type="submit" className="btn primary" disabled={staffPending}>
              Create admin
            </button>
          </div>
        </form>
      </div>

      <div className="card agent-profile-create-card">
        <div className="agent-profile-create-head">
          <div>
            <h2 className="admin-h2">Create agent</h2>
            <p className="muted agent-profile-lead">
              Staff login for counter sales. Add a clear face photo and ID details; data is stored for audit.
              Passengers cannot self-register as agents.
            </p>
          </div>
          <span className="agent-role-pill">Agent</span>
        </div>
        <form className="agent-profile-create-form" onSubmit={onCreateAgent}>
          <div className="agent-profile-create-layout">
            <div className="agent-photo-column">
              <label className="agent-photo-drop">
                <input
                  ref={agentPhotoInputRef}
                  type="file"
                  className="agent-file-input-hidden"
                  accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                  onChange={onAgentPhotoChange}
                  aria-label="Choose agent profile photo from device"
                />
                {photoPreview ? (
                  <span className="agent-avatar-frame agent-avatar-frame-lg">
                    <img src={photoPreview} alt="Selected portrait preview" className="agent-avatar-img" />
                    <span className="agent-photo-repick">Change photo</span>
                  </span>
                ) : (
                  <span className="agent-photo-placeholder">
                    <span className="agent-photo-placeholder-icon" aria-hidden />
                    <span className="agent-photo-placeholder-title">Add portrait</span>
                    <span className="agent-photo-placeholder-hint">
                      Click to upload · JPEG, PNG or WebP · up to 2&nbsp;MB
                    </span>
                  </span>
                )}
              </label>
            </div>
            <div className="agent-form-main">
              <section className="agent-form-section">
                <h3 className="agent-form-section-title">Account access</h3>
                <div className="agent-form-section-grid">
                  <label>
                    Work email (login)
                    <input name="email" type="email" required placeholder="agent@company.com" />
                  </label>
                  <label>
                    Full legal name
                    <input name="full_name" required minLength={2} placeholder="As on national ID" />
                  </label>
                  <label className="agent-form-span-2">
                    Password
                    <input name="password" type="password" minLength={8} required placeholder="Min. 8 characters" />
                  </label>
                </div>
              </section>
              <section className="agent-form-section">
                <h3 className="agent-form-section-title">Identity & address</h3>
                <div className="agent-kyc-grid">
                  <label>
                    National / ID number
                    <input name="national_id" required />
                  </label>
                  <label>
                    Date of birth
                    <input name="date_of_birth" type="date" required />
                  </label>
                  <label>
                    Voter ID
                    <input name="voter_id" required />
                  </label>
                  <label>
                    Mobile number
                    <input name="mobile_number" type="tel" required minLength={10} maxLength={20} />
                  </label>
                  <label>
                    Area
                    <input name="area" required />
                  </label>
                  <label>
                    Thana
                    <input name="thana" required />
                  </label>
                  <label className="agent-kyc-span-2">
                    Post office
                    <input name="post_office" required />
                  </label>
                </div>
              </section>
              <div className="agent-form-actions-bar">
                <button type="submit" className="btn primary" disabled={staffPending}>
                  {staffPending ? "Creating…" : "Create agent account"}
                </button>
              </div>
            </div>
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
                <th>Photo</th>
                <th>Email</th>
                <th>Name</th>
                <th>Role</th>
                <th>Agent profile</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((u) => (
                <tr key={u.id}>
                  <td className="admin-table-mono">{u.id}</td>
                  <td className="admin-table-avatar-cell">
                    <div className="user-table-face">
                      {u.role === "agent" && u.agent_profile?.profile_image_url ? (
                        <img
                          className="user-table-face-img"
                          src={agentPhotoSrc(u.agent_profile.profile_image_url)}
                          alt={`${u.full_name} portrait`}
                        />
                      ) : (
                        <span
                          className={
                            u.role === "agent"
                              ? "user-table-face-fallback user-table-face-fallback-agent"
                              : "user-table-face-fallback"
                          }
                          aria-hidden
                        >
                          {initialsFromName(u.full_name)}
                        </span>
                      )}
                    </div>
                  </td>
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
                      {roleOptionsForUser(u.role as Role).map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    {u.role === "agent" && u.agent_profile ? (
                      <div className="agent-table-profile">
                        <span className="agent-role-pill agent-role-pill-inline">Agent</span>
                        <p className="agent-table-profile-line">
                          <span className="agent-table-profile-label">ID</span>{" "}
                          <span className="mono">{u.agent_profile.national_id}</span>
                        </p>
                        <p className="agent-table-profile-line">
                          <span className="agent-table-profile-label">Mobile</span>{" "}
                          {u.agent_profile.mobile_number}
                        </p>
                        <p className="agent-table-profile-sub muted small">
                          {u.agent_profile.area}, {u.agent_profile.thana}
                        </p>
                      </div>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td>
                    <div className="admin-row-actions">
                      <button
                        type="button"
                        className="btn small primary"
                        disabled={(roleDraft[u.id] ?? u.role) === u.role}
                        onClick={() => saveRole(u.id)}
                      >
                        Save role
                      </button>
                      <button type="button" className="btn small ghost" onClick={() => setEditingUser(u)}>
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn small danger"
                        disabled={u.id === currentUser?.id}
                        title={u.id === currentUser?.id ? "Cannot delete your own account" : undefined}
                        onClick={() => void deleteUser(u)}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {editingUser && (
        <div className="modal-backdrop" role="presentation" onClick={() => setEditingUser(null)}>
          <div
            className="modal card agent-profile-edit-modal"
            role="dialog"
            aria-labelledby="edit-user-title"
            onClick={(ev) => ev.stopPropagation()}
          >
            <div className="agent-edit-modal-hero">
              <div className="agent-edit-modal-avatar-wrap">
                {agentEditPreview ? (
                  <img
                    src={agentEditPreview}
                    alt="New portrait preview"
                    className="agent-edit-modal-avatar"
                  />
                ) : editingUser.role === "agent" && editingUser.agent_profile?.profile_image_url ? (
                  <img
                    src={agentPhotoSrc(editingUser.agent_profile.profile_image_url)}
                    alt={`${editingUser.full_name} portrait`}
                    className="agent-edit-modal-avatar"
                  />
                ) : (
                  <span className="agent-edit-modal-avatar-fallback" aria-hidden>
                    {initialsFromName(editingUser.full_name)}
                  </span>
                )}
              </div>
              <div className="agent-edit-modal-hero-text">
                <h2 id="edit-user-title" className="agent-edit-modal-title">
                  Edit user
                </h2>
                <p className="agent-edit-modal-sub">{editingUser.full_name}</p>
                <p className="agent-edit-modal-meta muted small">
                  #{editingUser.id} · {editingUser.email}
                </p>
                <span
                  className={
                    editingUser.role === "agent"
                      ? "agent-role-pill agent-role-pill-hero"
                      : editingUser.role === "admin"
                        ? "agent-role-pill agent-role-pill-admin"
                        : "agent-role-pill agent-role-pill-customer"
                  }
                >
                  {editingUser.role}
                </span>
              </div>
            </div>
            <form className="agent-edit-modal-form" onSubmit={(ev) => void submitEdit(ev)}>
              <section className="agent-form-section agent-form-section-tight">
                <h3 className="agent-form-section-title">Account</h3>
                <div className="agent-form-section-grid">
                  <label>
                    Email
                    <input
                      type="email"
                      value={editEmail}
                      onChange={(ev) => setEditEmail(ev.target.value)}
                      required
                    />
                  </label>
                  <label>
                    Full name
                    <input
                      value={editFullName}
                      onChange={(ev) => setEditFullName(ev.target.value)}
                      required
                      minLength={2}
                    />
                  </label>
                  <label className="agent-form-span-2">
                    New password (optional)
                    <input
                      type="password"
                      value={editPassword}
                      onChange={(ev) => setEditPassword(ev.target.value)}
                      minLength={8}
                      placeholder="Leave blank to keep current password"
                      autoComplete="new-password"
                    />
                  </label>
                </div>
              </section>
              {editingUser.role === "agent" && editingUser.agent_profile && (
                <section className="agent-form-section agent-form-section-tight">
                  <h3 className="agent-form-section-title">Agent profile</h3>
                  {agentEditPreview ? (
                    <p className="agent-edit-photo-note muted small">
                      New portrait is shown in the header. Save to apply, or pick another file below.
                    </p>
                  ) : null}
                  <label className="agent-photo-drop agent-photo-drop-compact">
                    <input
                      ref={agentEditPhotoRef}
                      type="file"
                      className="agent-file-input-hidden"
                      accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                      onChange={onAgentEditPhotoChange}
                      aria-label="Replace profile photo"
                    />
                    <span className="agent-photo-placeholder agent-photo-placeholder-inline">
                      <span className="agent-photo-placeholder-icon agent-photo-placeholder-icon-sm" aria-hidden />
                      <span className="agent-photo-placeholder-title">Replace photo (optional)</span>
                      <span className="agent-photo-placeholder-hint">JPEG, PNG or WebP · up to 2&nbsp;MB</span>
                    </span>
                  </label>
                  <div className="agent-kyc-grid">
                    <label>
                      National / ID
                      <input
                        value={editNationalId}
                        onChange={(ev) => setEditNationalId(ev.target.value)}
                        required
                      />
                    </label>
                    <label>
                      Date of birth
                      <input
                        type="date"
                        value={editDob}
                        onChange={(ev) => setEditDob(ev.target.value)}
                        required
                      />
                    </label>
                    <label>
                      Voter ID
                      <input value={editVoterId} onChange={(ev) => setEditVoterId(ev.target.value)} required />
                    </label>
                    <label>
                      Mobile
                      <input value={editMobile} onChange={(ev) => setEditMobile(ev.target.value)} required />
                    </label>
                    <label>
                      Area
                      <input value={editArea} onChange={(ev) => setEditArea(ev.target.value)} required />
                    </label>
                    <label>
                      Thana
                      <input value={editThana} onChange={(ev) => setEditThana(ev.target.value)} required />
                    </label>
                    <label className="agent-kyc-span-2">
                      Post office
                      <input value={editPostOffice} onChange={(ev) => setEditPostOffice(ev.target.value)} required />
                    </label>
                  </div>
                </section>
              )}
              <div className="agent-edit-modal-footer">
                <button type="button" className="btn ghost" onClick={() => setEditingUser(null)}>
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
