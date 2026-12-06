import { useState } from "react";
import { downloadExport } from "../api";
import { PageHeader } from "../components/Layout";
import { IconDownload, IconExport, IconFile, IconReceipt } from "../components/Icons";
import { useToast } from "../components/Toast";
import { monthStartISO, todayISO } from "../format";
import type { ExportFormat } from "../types";

const FORMATS: {
  id: ExportFormat;
  title: string;
  badge: string;
  description: string;
  detail: string;
}[] = [
  {
    id: "csv",
    title: "Generic CSV",
    badge: "Full detail",
    description: "Every field and line item in a portable, spreadsheet-friendly file.",
    detail: "Date · Vendor · Invoice · Currency · Category · Description · Qty · Unit · Amount · Tax · Total · Notes",
  },
  {
    id: "quickbooks",
    title: "QuickBooks CSV",
    badge: "Expenses",
    description: "Columns that map cleanly onto the QuickBooks Online expense import wizard.",
    detail: "Date · Payee · Description · Amount · Tax · Currency · Invoice No. · Category",
  },
  {
    id: "xero",
    title: "Xero bills CSV",
    badge: "Bills",
    description: "One row per line item, ready for the Xero bill import template.",
    detail: "ContactName · InvoiceNumber · InvoiceDate · Description · Quantity · UnitAmount · TaxAmount · Currency",
  },
];

export function ExportsPage() {
  const { notify } = useToast();
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState<ExportFormat | null>(null);

  function lastThirtyDays() {
    const start = new Date();
    start.setDate(start.getDate() - 30);
    setDateFrom(start.toISOString().slice(0, 10));
    setDateTo(todayISO());
  }

  function thisYear() {
    setDateFrom(`${new Date().getFullYear()}-01-01`);
    setDateTo(todayISO());
  }

  async function download(format: ExportFormat) {
    if (dateFrom && dateTo && dateFrom > dateTo) {
      notify("The start date must be before the end date.", "error");
      return;
    }
    setBusy(format);
    try {
      await downloadExport(format, { dateFrom, dateTo, status });
      notify("Export downloaded.", "success");
    } catch {
      notify("Export failed. Try a shorter date range.", "error");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="page">
      <PageHeader
        title="Accounting exports"
        subtitle="Take clean data with you. No proprietary connector, no lock-in."
        actions={<span className="license-chip"><IconReceipt size={15} /> AGPL-3.0</span>}
      />

      <section className="panel export-filter">
        <div>
          <h2>Export range</h2>
          <p>Filter by document date. Blank means all time.</p>
          <div className="preset-row">
            <button type="button" className="preset" onClick={() => { setDateFrom(monthStartISO()); setDateTo(todayISO()); }}>This month</button>
            <button type="button" className="preset" onClick={lastThirtyDays}>Last 30 days</button>
            <button type="button" className="preset" onClick={thisYear}>This year</button>
            <button type="button" className="preset" onClick={() => { setDateFrom(""); setDateTo(""); }}>All time</button>
          </div>
        </div>
        <div className="export-controls">
          <label className="field">
            <span>From</span>
            <input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} />
          </label>
          <label className="field">
            <span>To</span>
            <input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} />
          </label>
          <label className="field">
            <span>Status</span>
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="">All except failed</option>
              <option value="reviewed">Reviewed only</option>
              <option value="needs_review">Needs review</option>
            </select>
          </label>
        </div>
      </section>

      <div className="export-grid">
        {FORMATS.map((format) => (
          <article className="panel export-card" key={format.id}>
            <div className="export-icon"><IconFile size={24} /></div>
            <div className="export-card-head">
              <h2>{format.title}</h2>
              <span className="chip">{format.badge}</span>
            </div>
            <p>{format.description}</p>
            <code>{format.detail}</code>
            <button
              type="button"
              className="btn btn-primary btn-block"
              disabled={busy !== null}
              onClick={() => void download(format.id)}
            >
              <IconDownload size={16} />
              {busy === format.id ? "Preparing…" : "Download CSV"}
            </button>
          </article>
        ))}
      </div>

      <section className="panel export-help">
        <div className="export-help-icon"><IconExport size={22} /></div>
        <div>
          <h3>Import notes</h3>
          <p>
            Text fields starting with <code>=</code>, <code>+</code>, <code>-</code> or <code>@</code>{" "}
            are prefixed with an apostrophe to prevent spreadsheet formula injection. Xero account
            codes and tax types are intentionally blank so your organisation can map them during
            import. Amounts are exported in the currency recorded on each document; ReceiptForge
            does not perform FX conversion.
          </p>
        </div>
      </section>
    </div>
  );
}
