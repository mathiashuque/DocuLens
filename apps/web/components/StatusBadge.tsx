import type { Dictionary } from "@/lib/i18n/dictionary";
import type { DocumentStatus } from "@/lib/document-schema";

const STYLES: Record<DocumentStatus, string> = {
  parsed: "bg-success text-success-ink ring-success-line",
  ocr_required: "bg-warning text-warning-ink ring-warning-line",
  ocr_pending: "bg-accent-soft text-accent-strong ring-accent/20",
};

export function StatusBadge({ status, dict }: { status: DocumentStatus; dict: Dictionary["status"] }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${STYLES[status]}`}
    >
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
      {dict[status]}
    </span>
  );
}
