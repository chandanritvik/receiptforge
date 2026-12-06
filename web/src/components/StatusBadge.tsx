import type { DocumentStatus } from "../types";
import { statusLabel } from "../format";

export function StatusBadge({ status }: { status: DocumentStatus }) {
  return (
    <span className={`badge badge-${status}`}>
      {(status === "processing" || status === "queued") && <span className="pulse-dot" />}
      {statusLabel(status)}
    </span>
  );
}
