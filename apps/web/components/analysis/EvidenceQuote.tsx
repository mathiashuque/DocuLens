import type { CSSProperties } from "react";

import { interpolate } from "@/lib/i18n/interpolate";

/**
 * Renders one evidence page/quote pair with a visible quote (never hidden
 * exclusively behind hover). The chat route no longer renders raw pages, so
 * this shows the physical page number as plain text rather than a jump link
 * to a page anchor that no longer exists.
 */
export function EvidenceQuote({
  page,
  quote,
  pageLabel,
  markDelayMs = 0,
}: {
  page: number;
  quote: string;
  pageLabel: string;
  /** When the highlighter starts, so several quotes can be marked in turn. */
  markDelayMs?: number;
}) {
  return (
    <figure className="mt-2 rounded-md border-y border-r border-l-2 border-hairline border-l-accent bg-surface py-2 pr-3 pl-3">
      <blockquote className="whitespace-pre-wrap break-words text-sm leading-6 text-ink">
        <span className="evidence-mark evidence-mark-sweep" style={{ "--mark-delay": `${markDelayMs}ms` } as CSSProperties}>
          &ldquo;{quote}&rdquo;
        </span>
      </blockquote>
      <figcaption className="mt-2 text-xs font-medium text-ink-subtle">
        {interpolate(pageLabel, { page })}
      </figcaption>
    </figure>
  );
}
