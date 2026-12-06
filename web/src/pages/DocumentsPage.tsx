import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { EmptyState, PageHeader, Spinner } from "../components/Layout";
import {
  IconChevronLeft,
  IconChevronRight,
  IconDocuments,
  IconSearch,
  IconUpload,
} from "../components/Icons";
import { StatusBadge } from "../components/StatusBadge";
import { useToast } from "../components/Toast";
import { formatDate, formatMoney } from "../format";
import type { DocumentListResponse, DocumentStatus } from "../types";

const STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: "", label: "All statuses" },
  { value: "needs_review", label: "Needs review" },
  { value: "reviewed", label: "Reviewed" },
  { value: "processing", label: "Processing" },
  { value: "queued", label: "Queued" },
  { value: "failed", label: "Failed" },
];

const VALID_STATUSES = new Set(STATUS_OPTIONS.map((option) => option.value).filter(Boolean));

export function DocumentsPage() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { notify } = useToast();
  const [search, setSearch] = useState(params.get("q") ?? "");
  const [data, setData] = useState<DocumentListResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const rawStatus = params.get("status") ?? "";
  const status = VALID_STATUSES.has(rawStatus) ? rawStatus : "";
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);
  const queryParam = params.get("q") ?? "";

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      const current = params.get("q") ?? "";
      if (search === current) return;
      const next = new URLSearchParams(params);
      if (search.trim()) next.set("q", search.trim());
      else next.delete("q");
      next.delete("page");
      setParams(next, { replace: true });
    }, 350);
    return () => window.clearTimeout(timeout);
  }, [search, params, setParams]);

  const load = useCallback(
    async (signal: AbortSignal) => {
      setLoading(true);
      const query = new URLSearchParams();
      query.set("page", String(page));
      query.set("page_size", "20");
      if (status) query.set("status", status);
      if (queryParam) query.set("q", queryParam);
      try {
        const result = await api<DocumentListResponse>(`/api/documents?${query.toString()}`, {
          signal,
        });
        setData(result);
      } catch (error) {
        if ((error as Error).name === "AbortError") return;
        notify("Could not load documents.", "error");
      } finally {
        setLoading(false);
      }
    },
    [page, status, queryParam, notify]
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  function updateStatus(value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set("status", value);
    else next.delete("status");
    next.delete("page");
    setParams(next);
  }

  function goToPage(nextPage: number) {
    const next = new URLSearchParams(params);
    if (nextPage <= 1) next.delete("page");
    else next.set("page", String(nextPage));
    setParams(next);
  }

  const hasFilters = Boolean(search.trim() || status);

  return (
    <div className="page">
      <PageHeader
        title="Documents"
        subtitle="Search the full archive, including OCR text and line items."
        actions={
          <Link to="/upload" className="btn btn-primary">
            <IconUpload size={17} /> Upload
          </Link>
        }
      />

      <section className="panel">
        <div className="filter-bar">
          <label className="search-field">
            <IconSearch size={17} />
            <input
              type="search"
              placeholder="Search vendor, invoice number, notes or text…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          <select value={status} onChange={(event) => updateStatus(event.target.value)}>
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          {hasFilters && (
            <button
              type="button"
              className="text-button"
              onClick={() => {
                setSearch("");
                setParams({});
              }}
            >
              Clear
            </button>
          )}
          <span className="result-count">
            {data ? `${data.total} document${data.total === 1 ? "" : "s"}` : "…"}
          </span>
        </div>

        {loading && !data ? (
          <Spinner label="Searching archive" />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            icon={<IconDocuments size={30} />}
            title={hasFilters ? "No matching documents" : "Your archive is empty"}
            body={
              hasFilters
                ? "Try a different vendor name, invoice number or status filter."
                : "Upload a PDF or photo of a receipt to extract its fields locally."
            }
            action={
              hasFilters ? (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => {
                    setSearch("");
                    setParams({});
                  }}
                >
                  Clear filters
                </button>
              ) : (
                <Link to="/upload" className="btn btn-primary">Upload a receipt</Link>
              )
            }
          />
        ) : (
          <>
            <div className={`table-wrap ${loading ? "table-loading" : ""}`}>
              <table className="data-table documents-table">
                <thead>
                  <tr>
                    <th>Document</th>
                    <th>Date</th>
                    <th>Category</th>
                    <th className="align-right">Total</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((document) => (
                    <tr
                      key={document.id}
                      className="clickable-row"
                      onClick={() => navigate(`/documents/${document.id}`)}
                    >
                      <td>
                        <div className="vendor-cell">
                          <span className="vendor-name">
                            {document.vendor || document.original_filename}
                          </span>
                          <small>
                            {document.invoice_number
                              ? `#${document.invoice_number}`
                              : document.original_filename}
                          </small>
                        </div>
                      </td>
                      <td>{formatDate(document.doc_date)}</td>
                      <td>{document.category || <span className="muted">—</span>}</td>
                      <td className="align-right">{formatMoney(document.total, document.currency)}</td>
                      <td><StatusBadge status={document.status as DocumentStatus} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="pagination">
              <span>
                Page {data.page} of {data.pages || 1} · {data.total} results
              </span>
              <div className="pagination-buttons">
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  disabled={data.page <= 1}
                  onClick={() => goToPage(data.page - 1)}
                >
                  <IconChevronLeft size={16} /> Previous
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  disabled={data.page >= data.pages}
                  onClick={() => goToPage(data.page + 1)}
                >
                  Next <IconChevronRight size={16} />
                </button>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
