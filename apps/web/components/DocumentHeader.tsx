import { StatusBadge } from "@/components/StatusBadge";
import type { Dictionary } from "@/lib/i18n/dictionary";
import type { Document, DocumentPage } from "@/lib/document-schema";
import { formatPageList } from "@/lib/format";
import { interpolate } from "@/lib/i18n/interpolate";

function pagesWith(document: Document, status: DocumentPage["text_status"]): string {
  return formatPageList(
    document.pages.filter((page) => page.text_status === status).map((page) => page.page_number)
  );
}

/**
 * Compact chat-workspace identity strip: filename and status only. No back
 * link of its own — the global brand mark in the app shell already goes
 * home, so this doesn't duplicate that affordance in a second header-shaped
 * row. No page counts, upload timestamp, or other inspection metadata — the
 * `/documents/[documentId]` route is a focused chat, not a summary dashboard.
 */
export function DocumentHeader({ document, dict }: { document: Document; dict: Dictionary }) {
  const transcribed = pagesWith(document, "transcribed");
  const unread = pagesWith(document, "unread");
  return (
    <div className="flex flex-col gap-3 border-b border-hairline pb-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <h1 className="min-w-0 break-words text-lg font-semibold tracking-tight text-ink">
          {document.filename}
        </h1>
        <StatusBadge status={document.status} dict={dict.status} />
      </div>

      {document.status === "ocr_required" ? (
        <div
          role="alert"
          className="rounded-md border border-warning-line bg-warning px-4 py-3 text-sm text-warning-ink"
        >
          {dict.document.ocrRequiredBody}
        </div>
      ) : null}

      {document.status === "parsed" && (transcribed || unread) ? (
        <div className="flex flex-col gap-1 rounded-md border border-hairline bg-surface-muted px-4 py-3 text-sm text-ink-muted">
          {transcribed ? <p>{interpolate(dict.document.transcribedPages, { pages: transcribed })}</p> : null}
          {unread ? <p>{interpolate(dict.document.unreadPages, { pages: unread })}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
