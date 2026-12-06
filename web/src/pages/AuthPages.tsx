import { useState, type FormEvent, type ReactNode } from "react";
import { ApiError } from "../api";
import { useAuth } from "../auth";
import { IconCheck, IconReceipt, IconSparkles, LogoMark } from "../components/Icons";

function BrandPanel() {
  return (
    <aside className="auth-brand">
      <div className="auth-brand-top">
        <LogoMark size={44} />
        <span className="auth-wordmark">ReceiptForge</span>
      </div>
      <div className="auth-brand-copy">
        <span className="eyebrow">
          <IconSparkles size={15} /> Self-hosted · AGPL-3.0
        </span>
        <h1>Your receipts. Your data. Your server.</h1>
        <p>
          Capture invoices with local OCR, correct the details, and export clean books — without
          sending a single page to a proprietary API.
        </p>
        <ul className="auth-features">
          <li>
            <IconCheck size={17} /> PaddleOCR, Docling and Tesseract
          </li>
          <li>
            <IconCheck size={17} /> QuickBooks, Xero and CSV exports
          </li>
          <li>
            <IconCheck size={17} /> One-command Docker deployment
          </li>
        </ul>
      </div>
      <div className="auth-brand-foot">
        <IconReceipt size={18} />
        <span>No telemetry. No paywalled features. No vendor lock-in.</span>
      </div>
    </aside>
  );
}

function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="auth-layout">
      <BrandPanel />
      <main className="auth-main">
        <div className="auth-card">{children}</div>
        <p className="auth-legal">ReceiptForge is free software licensed under AGPL-3.0-or-later.</p>
      </main>
    </div>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(email, password);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell>
      <span className="eyebrow">Welcome back</span>
      <h2>Sign in</h2>
      <p className="auth-subtitle">Use the account created during first-run setup.</p>
      <form onSubmit={onSubmit} className="stack">
        {error && <div className="form-error">{error}</div>}
        <label className="field">
          <span>Email</span>
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="username"
            required
            autoFocus
          />
        </label>
        <label className="field">
          <span>Password</span>
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </AuthShell>
  );
}

export function SetupPage() {
  const { setup } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await setup(name, email, password);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not create the account.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell>
      <span className="eyebrow">First run</span>
      <h2>Create your owner account</h2>
      <p className="auth-subtitle">
        This instance has no users yet. The first account owns the archive.
      </p>
      <form onSubmit={onSubmit} className="stack">
        {error && <div className="form-error">{error}</div>}
        <label className="field">
          <span>Name</span>
          <input
            type="text"
            value={name}
            onChange={(event) => setName(event.target.value)}
            autoComplete="name"
            placeholder="Alex Morgan"
            autoFocus
          />
        </label>
        <label className="field">
          <span>Email</span>
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="username"
            required
          />
        </label>
        <div className="field-row">
          <label className="field">
            <span>Password</span>
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="new-password"
              minLength={8}
              required
            />
          </label>
          <label className="field">
            <span>Confirm</span>
            <input
              type="password"
              value={confirm}
              onChange={(event) => setConfirm(event.target.value)}
              autoComplete="new-password"
              minLength={8}
              required
            />
          </label>
        </div>
        <p className="form-hint">At least 8 characters. Stored as a salted scrypt hash.</p>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Creating instance…" : "Create account & open ReceiptForge"}
        </button>
      </form>
    </AuthShell>
  );
}
