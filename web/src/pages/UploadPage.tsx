import { useEffect, useState } from "react";
import { api } from "../api";
import { PageHeader } from "../components/Layout";
import { IconCheck, IconFile, IconSparkles, IconUpload } from "../components/Icons";
import { UploadZone } from "../components/UploadZone";
import { useToast } from "../components/Toast";
import type { SystemInfo } from "../types";

export function UploadPage() {
  const [maxMb, setMaxMb] = useState(20);
  const { notify } = useToast();

  useEffect(() => {
    api<SystemInfo>("/api/system/info")
      .then((info) => setMaxMb(info.max_upload_mb))
      .catch(() => undefined);
  }, []);

  return (
    <div className="page">
      <PageHeader
        title="Upload receipts"
        subtitle="Drop invoices, receipts or photos. Extraction starts on your server immediately."
      />

      <div className="upload-layout">
        <section className="panel upload-main">
          <UploadZone
            maxMb={maxMb}
            onUploaded={() => notify("Uploaded. Local extraction is running.", "success")}
          />
          <div className="upload-notes">
            <div>
              <IconFile size={18} />
              <span>
                <strong>PDFs and images</strong>
                Digital PDFs use their text layer; scans and photos are OCR'd.
              </span>
            </div>
            <div>
              <IconSparkles size={18} />
              <span>
                <strong>Automatic fields</strong>
                Vendor, date, amount, tax, invoice number and line items are extracted for review.
              </span>
            </div>
            <div>
              <IconCheck size={18} />
              <span>
                <strong>Private by design</strong>
                Files stay in your storage volume. No third-party APIs are called.
              </span>
            </div>
          </div>
        </section>

        <aside className="side-stack">
          <section className="panel">
            <div className="panel-head">
              <div>
                <h2>How processing works</h2>
                <p>Fully local pipeline.</p>
              </div>
            </div>
            <ol className="pipeline-list">
              <li>
                <span>1</span>
                <div>
                  <strong>Validate & store</strong>
                  <p>Magic-byte checks, size limits and a random storage filename.</p>
                </div>
              </li>
              <li>
                <span>2</span>
                <div>
                  <strong>Read the document</strong>
                  <p>PyMuPDF text layer, then Tesseract or PaddleOCR for scans.</p>
                </div>
              </li>
              <li>
                <span>3</span>
                <div>
                  <strong>Structure the fields</strong>
                  <p>Heuristics, optional Docling layout and optional local Ollama.</p>
                </div>
              </li>
              <li>
                <span>4</span>
                <div>
                  <strong>Review & export</strong>
                  <p>Correct anything, then push clean CSV to QuickBooks or Xero.</p>
                </div>
              </li>
            </ol>
          </section>

          <section className="panel tip-card">
            <IconUpload size={22} />
            <h3>Better scans, better results</h3>
            <p>
              Keep the whole receipt in frame, avoid harsh shadows, and prefer 300 DPI scans for
              small thermal receipts.
            </p>
          </section>
        </aside>
      </div>
    </div>
  );
}
