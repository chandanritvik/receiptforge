import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { PageHeader, Spinner } from "../components/Layout";
import {
  IconCheck,
  IconLogout,
  IconReceipt,
  IconSettings,
  IconShield,
  IconSparkles,
  IconX,
} from "../components/Icons";
import { useToast } from "../components/Toast";
import { formatBytes } from "../format";
import type { SystemInfo } from "../types";

export function SettingsPage() {
  const { refresh } = useAuth();
  const { notify } = useToast();
  const [info, setInfo] = useState<SystemInfo | null>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<SystemInfo>("/api/system/info")
      .then(setInfo)
      .catch(() => notify("Could not load system information.", "error"));
  }, [notify]);

  async function changePassword(event: FormEvent) {
    event.preventDefault();
    if (newPassword.length < 8) {
      notify("New password must be at least 8 characters.", "error");
      return;
    }
    if (newPassword !== confirmPassword) {
      notify("New passwords do not match.", "error");
      return;
    }
    setBusy(true);
    try {
      await api<void>("/api/auth/password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      notify("Password changed. Sign in again with the new password.", "success");
      await refresh();
    } catch {
      notify("Could not change the password. Check your current password.", "error");
    } finally {
      setBusy(false);
    }
  }

  async function revokeSessions() {
    if (!window.confirm("Sign out of every browser session, including this one?")) return;
    try {
      await api<void>("/api/auth/sessions/revoke-all", { method: "POST" });
      notify("All sessions revoked.", "success");
      await refresh();
    } catch {
      notify("Could not revoke sessions.", "error");
    }
  }

  if (!info) return <Spinner label="Loading settings" />;

  return (
    <div className="page">
      <PageHeader
        title="Settings"
        subtitle="Instance health, local extraction capabilities and account security."
      />

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>Instance</h2>
            <p>Runtime information for this ReceiptForge deployment.</p>
          </div>
          <span className="license-chip"><IconReceipt size={15} /> v{info.version}</span>
        </div>
        <div className="info-grid">
          <div className="info-tile">
            <span>Environment</span>
            <strong>{info.environment}</strong>
          </div>
          <div className="info-tile">
            <span>Documents</span>
            <strong>{info.document_count}</strong>
          </div>
          <div className="info-tile">
            <span>File storage</span>
            <strong>{formatBytes(info.storage_bytes)}</strong>
          </div>
          <div className="info-tile">
            <span>Upload limit</span>
            <strong>{info.max_upload_mb} MB</strong>
          </div>
          <div className="info-tile">
            <span>Session lifetime</span>
            <strong>{info.session_days} days</strong>
          </div>
          <div className="info-tile">
            <span>Ollama model</span>
            <strong>{info.ollama_model ?? "disabled"}</strong>
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>Local extraction engines</h2>
            <p>Optional components are detected at runtime.</p>
          </div>
          <IconSparkles size={18} />
        </div>
        <div className="capability-list">
          {info.capabilities.map((capability) => (
            <div className="capability" key={capability.name}>
              <span className={`capability-dot ${capability.available ? "on" : "off"}`}>
                {capability.available ? <IconCheck size={13} /> : <IconX size={13} />}
              </span>
              <div>
                <strong>{capability.name}</strong>
                <p>{capability.detail}</p>
              </div>
              <span className={`chip ${capability.available ? "chip-green" : ""}`}>
                {capability.available ? "ready" : "unavailable"}
              </span>
            </div>
          ))}
        </div>
      </section>

      <div className="settings-grid">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Change password</h2>
              <p>Changing it revokes all active sessions.</p>
            </div>
            <IconSettings size={18} />
          </div>
          <form className="stack" onSubmit={changePassword}>
            <label className="field">
              <span>Current password</span>
              <input
                type="password"
                value={currentPassword}
                onChange={(event) => setCurrentPassword(event.target.value)}
                autoComplete="current-password"
                required
              />
            </label>
            <div className="field-row">
              <label className="field">
                <span>New password</span>
                <input
                  type="password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </label>
              <label className="field">
                <span>Confirm</span>
                <input
                  type="password"
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </label>
            </div>
            <button type="submit" className="btn btn-secondary" disabled={busy}>
              {busy ? "Updating…" : "Update password"}
            </button>
          </form>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Security</h2>
              <p>Defaults chosen for a private self-hosted instance.</p>
            </div>
            <IconShield size={18} />
          </div>
          <ul className="check-list">
            <li><IconCheck size={15} /> Passwords hashed with salted scrypt</li>
            <li><IconCheck size={15} /> Opaque session tokens, HttpOnly + SameSite cookies</li>
            <li><IconCheck size={15} /> Cross-origin mutations rejected by Origin checks</li>
            <li><IconCheck size={15} /> Magic-byte upload validation and size caps</li>
            <li><IconCheck size={15} /> CSV formula-injection protection</li>
            <li><IconCheck size={15} /> No telemetry, analytics or proprietary API calls</li>
          </ul>
          <button type="button" className="btn btn-danger-ghost" onClick={() => void revokeSessions()}>
            <IconLogout size={16} /> Sign out everywhere
          </button>
          <p className="muted small">
            For internet-facing deployments, terminate TLS at a reverse proxy and set{" "}
            <code>COOKIE_SECURE=true</code>.
          </p>
        </section>
      </div>

      <section className="panel license-panel">
        <div>
          <h2>Free software</h2>
          <p>
            ReceiptForge is licensed under the GNU Affero General Public License v3.0 or later.
            You can inspect, modify and self-host it without paywalled features. If you run a
            modified version as a network service, the AGPL requires you to offer its source.
          </p>
        </div>
        <a
          className="btn btn-ghost"
          href="https://www.gnu.org/licenses/agpl-3.0.html"
          target="_blank"
          rel="noreferrer"
        >
          Read the license
        </a>
      </section>
    </div>
  );
}
