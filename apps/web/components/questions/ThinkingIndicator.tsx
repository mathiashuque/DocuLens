import { PageScan } from "@/components/motion/PageScan";
import type { Dictionary } from "@/lib/i18n/dictionary";

/** Shown while an answer is pending: the lens is still reading the document. */
export function ThinkingIndicator({ dict }: { dict: Dictionary["questions"] }) {
  return (
    <div className="flex w-fit items-center rounded-card bg-surface-muted px-3.5 py-2.5" role="status">
      <PageScan size="sm" />
      <span className="sr-only">{dict.thinkingSr}</span>
    </div>
  );
}
