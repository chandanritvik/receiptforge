import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import {
  IconDashboard,
  IconDocuments,
  IconExport,
  IconLogout,
  IconMenu,
  IconReceipt,
  IconSettings,
  IconUpload,
  IconX,
  LogoMark,
} from "./Icons";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: IconDashboard, end: true },
  { to: "/documents", label: "Documents", icon: IconDocuments },
  { to: "/upload", label: "Upload", icon: IconUpload },
  { to: "/exports", label: "Exports", icon: IconExport },
  { to: "/settings", label: "Settings", icon: IconSettings },
];

export function Shell() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);

  const initials = (user?.name || user?.email || "?")
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");

  return (
    <div className="shell">
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="brand-row">
          <Link to="/" className="brand" onClick={() => setOpen(false)}>
            <LogoMark size={38} />
            <span>
              <strong>ReceiptForge</strong>
              <small>Private by default</small>
            </span>
          </Link>
          <button
            type="button"
            className="icon-button sidebar-close"
            aria-label="Close menu"
            onClick={() => setOpen(false)}
          >
            <IconX size={18} />
          </button>
        </div>

        <nav className="nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              onClick={() => setOpen(false)}
            >
              <item.icon size={19} />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-cta">
          <IconReceipt size={20} />
          <p>Everything stays on your server. OCR and extraction run locally.</p>
        </div>

        <div className="sidebar-footer">
          <div className="user-chip">
            <span className="avatar">{initials || "R"}</span>
            <span className="user-meta">
              <strong>{user?.name || "Owner"}</strong>
              <small>{user?.email}</small>
            </span>
          </div>
          <button type="button" className="logout-button" onClick={() => void logout()}>
            <IconLogout size={17} />
            Sign out
          </button>
          <span className="license-note">AGPL-3.0 · v0.1.0</span>
        </div>
      </aside>

      {open && (
        <button
          type="button"
          className="sidebar-overlay"
          aria-label="Close menu"
          onClick={() => setOpen(false)}
        />
      )}

      <div className="main">
        <header className="mobile-topbar">
          <button
            type="button"
            className="icon-button"
            aria-label="Open menu"
            onClick={() => setOpen(true)}
          >
            <IconMenu size={22} />
          </button>
          <Link to="/" className="mobile-brand">
            <LogoMark size={28} />
            ReceiptForge
          </Link>
          <Link to="/upload" className="icon-button" aria-label="Upload">
            <IconUpload size={21} />
          </Link>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
