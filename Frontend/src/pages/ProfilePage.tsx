import { FormEvent, useEffect, useState, type ChangeEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { patchMe, uploadMyAvatar } from "../api/auth";
import { ApiError } from "../api/http";
import { apiUrl } from "../config";
import { useAuth } from "../context/AuthContext";

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  return (parts[0]?.slice(0, 2) || "?").toUpperCase();
}

export function ProfilePage() {
  const { user, loading, refreshUser } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [avatarBusy, setAvatarBusy] = useState(false);
  const [avatarErr, setAvatarErr] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    setFullName(user.full_name);
    setEmail(user.email);
  }, [user]);

  if (!loading && !user) {
    return <Navigate to="/login" replace state={{ from: "/profile" }} />;
  }

  if (loading || !user) {
    return (
      <div className="page profile-page">
        <p className="muted">Loading profile…</p>
      </div>
    );
  }

  async function onSave(e: FormEvent) {
    e.preventDefault();
    if (!user) return;
    setErr(null);
    setMsg(null);
    const payload: { email?: string; full_name?: string; password?: string } = {};
    if (email.trim() !== user.email) payload.email = email.trim();
    if (fullName.trim() !== user.full_name) payload.full_name = fullName.trim();
    if (newPassword || confirmPassword) {
      if (newPassword.length < 8) {
        setErr("New password must be at least 8 characters.");
        return;
      }
      if (newPassword !== confirmPassword) {
        setErr("Password confirmation does not match.");
        return;
      }
      payload.password = newPassword;
    }
    if (Object.keys(payload).length === 0) {
      setErr("Change something before saving, or use quick links below.");
      return;
    }
    setSaving(true);
    try {
      await patchMe(payload);
      setNewPassword("");
      setConfirmPassword("");
      setMsg("Profile updated.");
      await refreshUser();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : "Could not save");
    } finally {
      setSaving(false);
    }
  }

  async function onAvatarPick(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setAvatarErr(null);
    setAvatarBusy(true);
    try {
      await uploadMyAvatar(file);
      setMsg("Profile photo updated. It will appear on printed tickets.");
      await refreshUser();
    } catch (ex) {
      setAvatarErr(ex instanceof ApiError ? ex.message : "Upload failed");
    } finally {
      setAvatarBusy(false);
    }
  }

  const roleLabel =
    user.role === "customer"
      ? "Passenger"
      : user.role === "agent"
        ? "Agent"
        : user.role === "admin"
          ? "Administrator"
          : user.role;

  return (
    <div className="page profile-page">
      <div className="profile-hero card">
        <div className="profile-avatar-wrap" aria-hidden="true">
          {user.avatar_url ? (
            <img src={apiUrl(user.avatar_url)} alt="" className="profile-avatar-img" />
          ) : (
            <span className="profile-avatar-initials">{initials(user.full_name)}</span>
          )}
        </div>
        <div className="profile-hero-text">
          <p className="profile-eyebrow">Your account</p>
          <h1>{user.full_name}</h1>
          <p className="muted profile-email">{user.email}</p>
          <div className="profile-badges">
            <span className="profile-role-pill">{roleLabel}</span>
            <span className="muted small">
              Member since {new Date(user.created_at).toLocaleDateString(undefined, { dateStyle: "medium" })}
            </span>
          </div>
          <div className="profile-photo-actions">
            <label className="btn ghost small">
              {avatarBusy ? "Uploading…" : user.avatar_url ? "Change photo" : "Add photo"}
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="sr-only"
                onChange={(ev) => void onAvatarPick(ev)}
                disabled={avatarBusy}
              />
            </label>
            <span className="muted small profile-photo-hint">
              JPEG, PNG, or WebP · max 2 MB · shown when you print your bus ticket
            </span>
          </div>
          {avatarErr && <p className="error-banner profile-photo-err">{avatarErr}</p>}
        </div>
      </div>

      <div className="profile-grid">
        <section className="card profile-edit-card">
          <h2>Account details</h2>
          <p className="muted small">Update how you appear on tickets and sign in.</p>
          <form className="book-form profile-form" onSubmit={onSave}>
            <label>
              Display name
              <input value={fullName} onChange={(e) => setFullName(e.target.value)} required minLength={2} />
            </label>
            <label>
              Email
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </label>
            <fieldset className="profile-password-fieldset">
              <legend className="muted small">Change password (optional)</legend>
              <label>
                New password
                <input
                  type="password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Leave blank to keep current"
                  minLength={8}
                />
              </label>
              <label>
                Confirm new password
                <input
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repeat new password"
                  minLength={8}
                />
              </label>
            </fieldset>
            {err && <p className="error-banner">{err}</p>}
            {msg && <p className="success-banner">{msg}</p>}
            <button type="submit" className="btn primary" disabled={saving}>
              {saving ? "Saving…" : "Save changes"}
            </button>
          </form>
        </section>

        <aside className="card profile-shortcuts">
          <h2>Shortcuts</h2>
          <nav className="profile-shortcut-list">
            <Link to="/" className="profile-shortcut">
              <span className="profile-shortcut-title">Search buses</span>
              <span className="muted small">Find trips and seats</span>
            </Link>
            <Link to="/bookings" className="profile-shortcut">
              <span className="profile-shortcut-title">My bookings</span>
              <span className="muted small">Tickets and trip details</span>
            </Link>
            {(user.role === "agent" || user.role === "admin") && (
              <>
                <Link to="/agent/desk" className="profile-shortcut">
                  <span className="profile-shortcut-title">Agent desk</span>
                  <span className="muted small">Counter sales</span>
                </Link>
                <Link to="/agent/account" className="profile-shortcut">
                  <span className="profile-shortcut-title">Commission account</span>
                  <span className="muted small">Payout requests</span>
                </Link>
              </>
            )}
            {user.role === "admin" && (
              <Link to="/admin" className="profile-shortcut">
                <span className="profile-shortcut-title">Admin</span>
                <span className="muted small">Operations dashboard</span>
              </Link>
            )}
          </nav>
        </aside>
      </div>

      {user.role === "agent" && user.agent_profile ? (
        <section className="card profile-agent-kyc">
          <h2>Agent verification</h2>
          <p className="muted small">
            KYC and contact details are managed by an administrator. To update them, ask your admin or contact
            support.
          </p>
          <dl className="profile-kyc-grid">
            <div>
              <dt>Mobile</dt>
              <dd>{user.agent_profile.mobile_number}</dd>
            </div>
            <div>
              <dt>Area</dt>
              <dd>{user.agent_profile.area}</dd>
            </div>
            <div>
              <dt>National ID</dt>
              <dd className="mono">{user.agent_profile.national_id}</dd>
            </div>
          </dl>
        </section>
      ) : null}
    </div>
  );
}
