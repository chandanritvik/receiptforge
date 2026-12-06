import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { PageHeader, Spinner } from "../components/Layout";
import {
  IconAlert,
  IconArrowRight,
  IconCheck,
  IconChevronLeft,
  IconDownload,
  IconEye,
  IconFile,
  IconPlus,
  IconRefresh,
  IconSparkles,
  IconTrash,
  IconUpload,
} from "../components/Icons";
import { StatusBadge } from "../components/StatusBadge";
import { useToast } from "../components/Toast";
import {
  confidencePercent,
  formatBytes,
  formatDate,
  formatDateTime,
  formatMoney,
} from "../format";
import type { DocumentRecord, DocumentStatus, LineItem } from "../types";

interface LineItemDraft {
  key: string;
  description: string;
  quantity: string;
  unit_price: string;
  amount: string;
  tax_amount: string;
}

interface Draft {
  vendor: string;
  doc_date: string;
  currency: string;
  subtotal: string;
  tax: string;
  total: string;
  invoice_number: string;
  category: string;
  notes: string;
  line_items: LineItemDraft[];
}

const CATEGORIES = [
  "Groceries",
  "Meals",
  "Travel",
  "Lodging",
  "Transport",
  "Fuel",
  "Office Supplies",
  "Software",
  "Cloud",
  "Utilities",
  "Healthcare",
  "Events",
  "Uncategorized",
];

function numberString(value: number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

function toDraft(document: DocumentRecord): Draft {
  return {
    vendor: document.vendor ?? "",
    doc_date: document.doc_date ?? "",
    currency: document.currency ?? "USD",
    subtotal: numberString(document.subtotal),
    tax: numberString(document.tax),
    total: numberString(document.total),
    invoice_number: document.invoice_number ?? "",
    category: document.category ?? "",
    notes: document.notes ?? "",
    line_items: document.line_items.map((item, index) => ({
      key: `existing-${item.id ?? index}`,
      description: item.description,
      quantity: numberString(item.quantity),
      unit_price: numberString(item.unit_price),
      amount: numberString(item.amount),
      tax_amount: numberString(item.tax_amount),
    })),
  };
}

function signature(draft: Draft): string {
  return JSON.stringify({
    ...draft,
    line_items: draft.line_items.map((item) => ({
      description: item.description,
      quantity: item.quantity,
      unit_price: item.unit_price,
      amount: item.amount,
      tax_amount: item.tax_amount,
    })),
  });
}

function toNumber(value: string): number | null {
  if (!value.trim()) return null;
  return Number(value);
}

function toLineItems(draft: Draft): LineItem[] {
  return draft.line_items
    .filter((item) => item.description.trim() || item.amount.trim())
    .map((item) => ({
      description: item.description.trim(),
      quantity: toNumber(item.quantity),
      unit_price: toNumber(item.unit_price),
      amount: toNumber(item.amount),
      tax_amount: toNumber(item.tax_amount),
    }));
}

export function DocumentDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { notify } = useToast();
  const [document, setDocument] = useState<DocumentRecord | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [baseline, setBaseline] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [showText, setShowText] = useState(false);
  const dirtyRef = useRef(false);
  const nextItemKey = useRef(1);

  const dirty = useMemo(
    () => Boolean(draft && baseline && signature(draft) !== baseline),
    [draft, baseline]
  );
  dirtyRef.current = dirty;

  const applyDocument = useCallback((next: DocumentRecord, force = false) => {
    setDocument(next);
    if (force || !dirtyRef.current) {
      const nextDraft = toDraft(next);
      setDraft(nextDraft);
      setBaseline(signature(nextDraft));
    }
  }, []);

  const load = useCallback(
    async (force = false) => {
      try {
        const result = await api<DocumentRecord>(`/api/documents/${id}`);
        applyDocument(result, force);
      } catch {
        notify("Document not found.", "error");
        navigate("/documents");
      } finally {
        setLoading(false);
      }
    },
    [id, applyDocument, notify, navigate]
  );

  useEffect(() => {
    void load(true);
  }, [load]);

  useEffect(() => {
    if (!document || !["queued", "processing"].includes(document.status)) return;
    const interval = window.setInterval(async () => {
      try {
        const next = await api<DocumentRecord>(`/api/documents/${id}`);
        applyDocument(next);
        if (!["queued", "processing"].includes(next.status)) {
          window.clearInterval(interval);
          if (next.status === "needs_review") {
            notify(
              dirtyRef.current
                ? "Extraction finished. Your unsaved edits were kept; reload to see extracted values."
                : "Extraction finished. Review the fields below.",
              "success"
            );
          }
        }
      } catch {
        window.clearInterval(interval);
      }
    }, 2500);
    return () => window.clearInterval(interval);
  }, [document, id, applyDocument, notify]);

  function update<K extends keyof Draft>(key: K, value: Draft[K]) {
    setDraft((current) => (current ? { ...current, [key]: value } : current));
  }

  function updateLine(index: number, key: keyof LineItemDraft, value: string) {
    setDraft((current) => {
      if (!current) return current;
      const items = current.line_items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [key]: value } : item
      );
      return { ...current, line_items: items };
    });
  }

  function addLine() {
    setDraft((current) =>
      current
        ? {
            ...current,
            line_items: [
              ...current.line_items,
              {
                key: `new-${nextItemKey.current++}`,
                description: "",
                quantity: "",
                unit_price: "",
                amount: "",
                tax_amount: "",
              },
            ],
          }
        : current
    );
  }

  function removeLine(index: number) {
    setDraft((current) =>
      current
        ? { ...current, line_items: current.line_items.filter((_, i) => i !== index) }
        : current
    );
  }

  async function save(status?: DocumentStatus) {
    if (!draft) return;
    if (!/^[A-Z]{3}$/.test(draft.currency.toUpperCase())) {
      notify("Currency must be a three-letter ISO code, such as USD.", "error");
      return;
    }
    const numbers = [draft.subtotal, draft.tax, draft.total].map(toNumber);
    if (numbers.some((value) => value !== null && !Number.isFinite(value))) {
      notify("Amounts must be valid numbers.", "error");
      return;
    }
    const lines = toLineItems(draft);
    if (
      lines.some(
        (item) =>
          (item.quantity !== null && !Number.isFinite(item.quantity)) ||
          (item.unit_price !== null && !Number.isFinite(item.unit_price)) ||
          (item.amount !== null && !Number.isFinite(item.amount))
      )
    ) {
      notify("Line item amounts must be valid numbers.", "error");
      return;
    }
    setSaving(true);
    try {
      const updated = await api<DocumentRecord>(`/api/documents/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          vendor: draft.vendor.trim() || null,
          doc_date: draft.doc_date || null,
          currency: draft.currency.toUpperCase(),
          subtotal: numbers[0],
          tax: numbers[1],
          total: numbers[2],
          invoice_number: draft.invoice_number.trim() || null,
          category: draft.category.trim() || null,
          notes: draft.notes.trim() || null,
          ...(status ? { status } : {}),
          line_items: lines,
        }),
      });
      applyDocument(updated, true);
      notify(status === "reviewed" ? "Marked as reviewed." : "Changes saved.", "success");
    } catch {
      notify("Could not save your changes.", "error");
    } finally {
      setSaving(false);
    }
  }

  async function reprocess() {
    if (!window.confirm("Run extraction again? This replaces the current extracted fields.")) {
      return;
    }
    try {
      const result = await api<DocumentRecord>(`/api/documents/${id}/reprocess`, {
        method: "POST",
      });
      applyDocument(result, true);
      notify("Re-extracting with the local pipeline…", "info");
    } catch {
      notify("Could not start extraction.", "error");
    }
  }

  async function remove() {
    if (!window.confirm("Delete this document and its stored file? This cannot be undone.")) {
      return;
    }
    try {
      await api<void>(`/api/documents/${id}`, { method: "DELETE" });
      notify("Document deleted.", "success");
      navigate("/documents");
    } catch {
      notify("Could not delete the document.", "error");
    }
  }

  if (loading || !document || !draft) return <Spinner label="Loading document" />;

  const meta = document.extraction_meta;
  const confidence = confidencePercent(meta?.confidence);
  const warnings = Array.from(
    new Set([...(meta?.warnings ?? []), ...(meta?.parser_warnings ?? [])])
  );
  const isPdf = document.mime_type === "application/pdf";
  const fileUrl = `/api/documents/${document.id}/file`;

  return (
    <div className="page detail-page">
      <div className="detail-topbar">
        <Link to="/documents" className="back-link">
          <IconChevronLeft size={17} /> All documents
        </Link>
        <div className="detail-actions">
          <button type="button" className="btn btn-ghost btn-sm mobile-only" onClick={() => setPreviewOpen((open) => !open)}>
            <IconEye size={16} /> {previewOpen ? "Hide file" : "View file"}
          </button>
          <a className="btn btn-ghost btn-sm" href={`${fileUrl}?download=1`}>
            <IconDownload size={16} /> Download
          </a>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => void reprocess()}>
            <IconRefresh size={16} /> Re-extract
          </button>
          <button type="button" className="btn btn-danger-ghost btn-sm" onClick={() => void remove()}>
            <IconTrash size={16} /> Delete
          </button>
        </div>
      </div>

      <PageHeader
        title={draft.vendor || document.original_filename}
        subtitle={`${document.original_filename} · ${formatBytes(document.size_bytes)} · uploaded ${formatDateTime(document.created_at)}`}
        actions={<StatusBadge status={document.status} />}
      />

      {document.status === "failed" && (
        <div className="form-error detail-error">
          <IconAlert size={18} />
          <div>
            <strong>Extraction failed</strong>
            <p>{document.error || "The local pipeline could not read this file."}</p>
            <button type="button" className="text-button" onClick={() => void reprocess()}>
              Try again
            </button>
          </div>
        </div>
      )}

      <div className="review-grid">
        <section className={`panel preview-pane ${previewOpen ? "preview-open" : ""}`}>
          <div className="panel-head preview-head">
            <div>
              <h2>Original document</h2>
              <p>{document.mime_type}</p>
            </div>
            <a className="icon-button" href={fileUrl} target="_blank" rel="noreferrer" aria-label="Open file in a new tab">
              <IconArrowRight size={18} />
            </a>
          </div>
          <div className="preview-frame">
            {isPdf ? (
              <iframe src={fileUrl} title={document.original_filename} />
            ) : (
              <img src={fileUrl} alt={document.original_filename} />
            )}
          </div>
        </section>

        <div className="editor-stack">
          <section className="panel">
            <div className="panel-head">
              <div>
                <h2>Review & correct</h2>
                <p>Edit any field the local extractor got wrong.</p>
              </div>
              {meta && (
                <div className={`confidence ${confidence >= 75 ? "high" : confidence >= 45 ? "medium" : "low"}`}>
                  <span>{confidence}%</span>
                  <small>confidence</small>
                </div>
              )}
            </div>

            <div className="form-grid">
              <label className="field field-span-2">
                <span>Vendor</span>
                <input
                  value={draft.vendor}
                  onChange={(event) => update("vendor", event.target.value)}
                  placeholder="Vendor or merchant"
                />
              </label>
              <label className="field">
                <span>Document date</span>
                <input
                  type="date"
                  value={draft.doc_date}
                  onChange={(event) => update("doc_date", event.target.value)}
                />
              </label>
              <label className="field">
                <span>Invoice number</span>
                <input
                  value={draft.invoice_number}
                  onChange={(event) => update("invoice_number", event.target.value)}
                  placeholder="INV-001"
                />
              </label>
              <label className="field">
                <span>Currency</span>
                <input
                  value={draft.currency}
                  onChange={(event) => update("currency", event.target.value.toUpperCase())}
                  maxLength={3}
                  placeholder="USD"
                />
              </label>
              <label className="field">
                <span>Category</span>
                <input
                  list="category-options"
                  value={draft.category}
                  onChange={(event) => update("category", event.target.value)}
                  placeholder="Meals"
                />
                <datalist id="category-options">
                  {CATEGORIES.map((category) => (
                    <option key={category} value={category} />
                  ))}
                </datalist>
              </label>
              <label className="field">
                <span>Subtotal</span>
                <input
                  type="number"
                  step="0.01"
                  value={draft.subtotal}
                  onChange={(event) => update("subtotal", event.target.value)}
                  placeholder="0.00"
                />
              </label>
              <label className="field">
                <span>Tax</span>
                <input
                  type="number"
                  step="0.01"
                  value={draft.tax}
                  onChange={(event) => update("tax", event.target.value)}
                  placeholder="0.00"
                />
              </label>
              <label className="field">
                <span>Total</span>
                <input
                  type="number"
                  step="0.01"
                  value={draft.total}
                  onChange={(event) => update("total", event.target.value)}
                  placeholder="0.00"
                />
              </label>
              <label className="field field-span-2">
                <span>Notes</span>
                <textarea
                  rows={2}
                  value={draft.notes}
                  onChange={(event) => update("notes", event.target.value)}
                  placeholder="Optional internal notes"
                />
              </label>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head">
              <div>
                <h2>Line items</h2>
                <p>{draft.line_items.length} item{draft.line_items.length === 1 ? "" : "s"}</p>
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={addLine}>
                <IconPlus size={15} /> Add item
              </button>
            </div>
            <div className="line-items">
              <div className="line-item-head">
                <span>Description</span>
                <span>Qty</span>
                <span>Unit price</span>
                <span>Amount</span>
                <span />
              </div>
              {draft.line_items.length === 0 && (
                <p className="muted small line-items-empty">
                  No line items yet. Add one or edit the totals above.
                </p>
              )}
              {draft.line_items.map((item, index) => (
                <div className="line-item-row" key={item.key}>
                  <input
                    value={item.description}
                    onChange={(event) => updateLine(index, "description", event.target.value)}
                    placeholder="Description"
                    aria-label="Line item description"
                  />
                  <input
                    type="number"
                    step="0.001"
                    value={item.quantity}
                    onChange={(event) => updateLine(index, "quantity", event.target.value)}
                    placeholder="1"
                    aria-label="Quantity"
                  />
                  <input
                    type="number"
                    step="0.01"
                    value={item.unit_price}
                    onChange={(event) => updateLine(index, "unit_price", event.target.value)}
                    placeholder="0.00"
                    aria-label="Unit price"
                  />
                  <input
                    type="number"
                    step="0.01"
                    value={item.amount}
                    onChange={(event) => updateLine(index, "amount", event.target.value)}
                    placeholder="0.00"
                    aria-label="Amount"
                  />
                  <button
                    type="button"
                    className="icon-button subtle"
                    onClick={() => removeLine(index)}
                    aria-label="Remove line item"
                  >
                    <IconTrash size={15} />
                  </button>
                </div>
              ))}
            </div>
          </section>

          <div className="save-bar">
            <span className={dirty ? "dirty-indicator" : "saved-indicator"}>
              {dirty ? "Unsaved changes" : `Saved ${formatDateTime(document.updated_at)}`}
            </span>
            <div>
              {document.status !== "reviewed" && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={saving}
                  onClick={() => void save("reviewed")}
                >
                  <IconCheck size={16} /> Save & mark reviewed
                </button>
              )}
              <button
                type="button"
                className="btn btn-primary"
                disabled={saving || !dirty}
                onClick={() => void save()}
              >
                {saving ? "Saving…" : "Save changes"}
              </button>
            </div>
          </div>

          {document.status !== "reviewed" && !dirty && (
            <p className="review-hint">
              <IconUpload size={14} /> Check the extracted values, then mark the document reviewed.
            </p>
          )}

          <section className="panel">
            <div className="panel-head">
              <div>
                <h2>Extraction details</h2>
                <p>How ReceiptForge read this document.</p>
              </div>
              <IconSparkles size={18} />
            </div>
            <div className="meta-grid">
              <div>
                <span>Text source</span>
                <strong>{meta?.text_source ?? "unknown"}</strong>
              </div>
              <div>
                <span>OCR engine</span>
                <strong>{meta?.ocr_engine ?? "none"}</strong>
              </div>
              <div>
                <span>Pages</span>
                <strong>{meta?.pages ?? 1}</strong>
              </div>
              <div>
                <span>Processing time</span>
                <strong>{meta?.duration_ms ? `${(meta.duration_ms / 1000).toFixed(1)}s` : "—"}</strong>
              </div>
              <div>
                <span>Docling layout</span>
                <strong>{meta?.docling_used ? "used" : "not used"}</strong>
              </div>
              <div>
                <span>Ollama</span>
                <strong>{meta?.llm_used ? "used" : "not used"}</strong>
              </div>
            </div>
            {meta?.fields && (
              <div className="field-pills">
                {Object.entries(meta.fields).map(([field, found]) => (
                  <span key={field} className={`field-pill ${found ? "found" : "missing"}`}>
                    {field.replace("_", " ")} {found ? <IconCheck size={13} /> : "·"}
                  </span>
                ))}
              </div>
            )}
            {warnings.length > 0 && (
              <ul className="warning-list">
                {warnings.map((warning) => (
                  <li key={warning}><IconAlert size={14} /> {warning}</li>
                ))}
              </ul>
            )}
            {meta?.confidence !== undefined && (
              <div className="confidence-bar">
                <span style={{ width: `${confidence}%` }} />
              </div>
            )}
          </section>

          <section className="panel">
            <button type="button" className="raw-text-toggle" onClick={() => setShowText((open) => !open)}>
              <span><IconFile size={17} /> Extracted text</span>
              <span>{showText ? "Hide" : "Show"} ({meta?.text_chars ?? document.raw_text?.length ?? 0} chars)</span>
            </button>
            {showText && (
              <pre className="raw-text">{document.raw_text || "No text was extracted."}</pre>
            )}
          </section>

          <p className="muted small">
            Last extracted {formatDateTime(document.processed_at)}. Document total{" "}
            {formatMoney(document.total, document.currency)} dated {formatDate(document.doc_date)}.
          </p>
        </div>
      </div>
    </div>
  );
}
