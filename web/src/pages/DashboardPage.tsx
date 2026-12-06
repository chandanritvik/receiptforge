import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { PageHeader, Spinner } from "../components/Layout";
import {
  IconArrowRight,
  IconCheck,
  IconClock,
  IconDocuments,
  IconReceipt,
  IconSparkles,
} from "../components/Icons";
import { StatusBadge } from "../components/StatusBadge";
import { UploadZone } from "../components/UploadZone";
import { formatDate, formatMoney } from "../format";
import { useToast } from "../components/Toast";
import type { DocumentListResponse, DocumentRecord, Stats } from "../types";

export function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [recent, setRecent] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const { notify } = useToast();

  const load = useCallback(async () => {
    try {
      const [statsResult, documents] = await Promise.all([
        api<Stats>("/api/stats"),
        api<DocumentListResponse>("/api/documents?page_size=5"),
      ]);
      setStats(statsResult);
      setRecent(documents.items);
    } catch {
      notify("Could not load the dashboard.", "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    void load();
  }, [load]);

  function onUploaded(document: DocumentRecord) {
    notify("Receipt uploaded. Extracting fields…", "success");
    setRecent((current) => [document, ...current].slice(0, 5));
    window.setTimeout(() => void load(), 2500);
  }

  if (loading && !stats) return <Spinner label="Loading dashboard" />;

  return (
    <div className="page">
      <PageHeader
        title="Dashboard"
        subtitle="A live view of your private document archive."
        actions={
          <Link to="/upload" className="btn btn-primary">
            Upload receipt
          </Link>
        }
      />

      <section className="stat-grid">
        <article className="stat-card">
          <div className="stat-icon"><IconDocuments size={21} /></div>
          <div>
            <span>Documents</span>
            <strong>{stats?.total_documents ?? 0}</strong>
            <small>{stats?.processing ? `${stats.processing} processing` : "Everything indexed"}</small>
          </div>
        </article>
        <article className="stat-card accent-amber">
          <div className="stat-icon"><IconClock size={21} /></div>
          <div>
            <span>Needs review</span>
            <strong>{stats?.needs_review ?? 0}</strong>
            <small>
              <Link to="/documents?status=needs_review">Review now →</Link>
            </small>
          </div>
        </article>
        <article className="stat-card accent-teal">
          <div className="stat-icon"><IconReceipt size={21} /></div>
          <div>
            <span>Spend this month</span>
            <strong>{formatMoney(stats?.month_spend ?? 0, stats?.currency ?? "USD")}</strong>
            <small>{stats?.month_documents ?? 0} documents dated this month</small>
          </div>
        </article>
        <article className="stat-card accent-blue">
          <div className="stat-icon"><IconCheck size={21} /></div>
          <div>
            <span>Reviewed</span>
            <strong>{stats?.reviewed ?? 0}</strong>
            <small>{stats?.failed ? `${stats.failed} failed` : "Ready for export"}</small>
          </div>
        </article>
      </section>

      {(stats?.needs_review ?? 0) > 0 && (
        <section className="callout">
          <div className="callout-icon"><IconSparkles size={20} /></div>
          <div>
            <strong>{stats?.needs_review} document{stats?.needs_review === 1 ? "" : "s"} waiting for review</strong>
            <p>Check extracted vendors, dates and totals before exporting to your books.</p>
          </div>
          <Link to="/documents?status=needs_review" className="btn btn-secondary">
            Start review <IconArrowRight size={16} />
          </Link>
        </section>
      )}

      <div className="dashboard-grid">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Recent documents</h2>
              <p>Newest uploads first.</p>
            </div>
            <Link to="/documents" className="text-button">View all →</Link>
          </div>
          {recent.length === 0 ? (
            <div className="empty-inline">
              <IconReceipt size={28} />
              <p>No documents yet. Drop your first receipt to see the magic.</p>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Vendor</th>
                    <th>Date</th>
                    <th className="align-right">Total</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((document) => (
                    <tr key={document.id} className="clickable-row">
                      <td>
                        <Link to={`/documents/${document.id}`} className="table-link">
                          <span className="vendor-name">{document.vendor || document.original_filename}</span>
                          <small>{document.invoice_number || document.category || "Uncategorised"}</small>
                        </Link>
                      </td>
                      <td>{formatDate(document.doc_date)}</td>
                      <td className="align-right">{formatMoney(document.total, document.currency)}</td>
                      <td><StatusBadge status={document.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <div className="side-stack">
          <section className="panel quick-upload">
            <div className="panel-head">
              <div>
                <h2>Quick capture</h2>
                <p>Local OCR starts immediately.</p>
              </div>
            </div>
            <UploadZone compact maxMb={20} onUploaded={onUploaded} />
          </section>

          <section className="panel">
            <div className="panel-head">
              <div>
                <h2>Top vendors</h2>
                <p>By document count.</p>
              </div>
            </div>
            {(stats?.top_vendors.length ?? 0) === 0 ? (
              <p className="muted small">Vendors appear after your first extraction.</p>
            ) : (
              <ul className="vendor-list">
                {stats?.top_vendors.map((vendor) => (
                  <li key={vendor.vendor}>
                    <span className="vendor-dot" />
                    <span className="vendor-list-name">{vendor.vendor}</span>
                    <span className="vendor-list-meta">
                      {vendor.count} · {formatMoney(vendor.total, stats.currency)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
