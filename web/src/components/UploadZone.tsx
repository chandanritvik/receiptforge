import { useRef, useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, uploadDocument } from "../api";
import type { DocumentRecord } from "../types";
import { IconAlert, IconCheck, IconFile, IconUpload, IconX } from "./Icons";

interface QueueItem {
  id: number;
  file: File;
  progress: number;
  state: "uploading" | "done" | "error";
  error?: string;
}

interface UploadZoneProps {
  compact?: boolean;
  maxMb?: number;
  onUploaded?: (document: DocumentRecord) => void;
}

const ALLOWED_EXTENSIONS = new Set(["pdf", "png", "jpg", "jpeg", "tif", "tiff", "webp"]);

export function UploadZone({ compact = false, maxMb = 20, onUploaded }: UploadZoneProps) {
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const nextId = useRef(1);

  function update(id: number, patch: Partial<QueueItem>) {
    setQueue((current) =>
      current.map((item) => (item.id === id ? { ...item, ...patch } : item))
    );
  }

  async function handleFiles(files: File[]) {
    if (!files.length) return;
    const entries: QueueItem[] = files.map((file) => {
      const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
      let error: string | undefined;
      if (!ALLOWED_EXTENSIONS.has(extension)) {
        error = "Unsupported file type. Use PDF, PNG, JPEG, TIFF or WebP.";
      } else if (file.size > maxMb * 1024 * 1024) {
        error = `File is larger than ${maxMb} MB.`;
      } else if (file.size === 0) {
        error = "File is empty.";
      }
      return {
        id: nextId.current++,
        file,
        progress: 0,
        state: error ? "error" : "uploading",
        error,
      };
    });

    setQueue((current) => [...entries, ...current].slice(0, 16));

    for (const entry of entries) {
      if (entry.state === "error") continue;
      try {
        const document = await uploadDocument(entry.file, (progress) => {
          update(entry.id, { progress });
        });
        update(entry.id, { state: "done", progress: 100 });
        onUploaded?.(document);
      } catch (error) {
        update(entry.id, {
          state: "error",
          error: error instanceof ApiError ? error.message : "Upload failed.",
        });
      }
    }
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    void handleFiles(Array.from(event.dataTransfer.files));
  }

  const hasFinished = queue.some((item) => item.state !== "uploading");

  return (
    <div className={compact ? "upload-zone compact" : "upload-zone"}>
      <div
        className={`dropzone ${dragging ? "dragging" : ""}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") inputRef.current?.click();
        }}
      >
        <div className="dropzone-icon">
          <IconUpload size={compact ? 22 : 28} />
        </div>
        <div>
          <strong>{compact ? "Drop a receipt to upload" : "Drop receipts here"}</strong>
          <p>
            or <span className="link-like">browse files</span> — PDF, PNG, JPEG, TIFF or WebP,
            up to {maxMb} MB each.
          </p>
        </div>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.webp,application/pdf,image/png,image/jpeg,image/tiff,image/webp"
          hidden
          onChange={(event) => {
            void handleFiles(Array.from(event.target.files ?? []));
            event.target.value = "";
          }}
        />
      </div>

      {queue.length > 0 && (
        <div className="upload-queue">
          {queue.map((item) => (
            <div key={item.id} className={`queue-item queue-${item.state}`}>
              <div className="queue-file-icon">
                {item.state === "done" ? (
                  <IconCheck size={16} />
                ) : item.state === "error" ? (
                  <IconAlert size={16} />
                ) : (
                  <IconFile size={16} />
                )}
              </div>
              <div className="queue-body">
                <div className="queue-line">
                  <span className="queue-name" title={item.file.name}>
                    {item.file.name}
                  </span>
                  <span className="queue-status">
                    {item.state === "done" && "Extracted"}
                    {item.state === "error" && item.error}
                    {item.state === "uploading" && `${item.progress}%`}
                  </span>
                </div>
                {item.state === "uploading" && (
                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: `${item.progress}%` }} />
                  </div>
                )}
                {item.state === "error" && <div className="queue-error">{item.error}</div>}
              </div>
              {item.state !== "uploading" && (
                <button
                  type="button"
                  className="icon-button subtle"
                  aria-label="Remove from list"
                  onClick={() => setQueue((current) => current.filter((row) => row.id !== item.id))}
                >
                  <IconX size={15} />
                </button>
              )}
            </div>
          ))}
          {hasFinished && !compact && (
            <div className="queue-footer">
              <button
                type="button"
                className="text-button"
                onClick={() => setQueue((current) => current.filter((item) => item.state === "uploading"))}
              >
                Clear finished
              </button>
              {" "}
              <Link to="/documents" className="text-button">
                View documents →
              </Link>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
