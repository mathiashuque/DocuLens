const SIZES = {
  sm: { width: 25, height: 30 },
  md: { width: 60, height: 72 },
} as const;

/**
 * The app's one "working on your document" picture: the lens from the logo
 * reading down a page. It says only that work is happening, never how much is
 * left, because the API reports no progress. CSS only (`page-scan-lens` in
 * `globals.css`), so under reduced motion the lens simply rests on the page.
 * Always decorative: the text beside it carries the status.
 */
export function PageScan({ size = "md" }: { size?: keyof typeof SIZES }) {
  return (
    <svg viewBox="0 0 30 36" {...SIZES[size]} fill="none" aria-hidden="true" className="shrink-0 overflow-visible">
      <rect x="2" y="1.5" width="22" height="31" rx="2.5" className="fill-surface stroke-ink-subtle/60" strokeWidth="1.4" />
      <path d="M6.5 8.5h13M6.5 14h10M6.5 19.5h13M6.5 25h8" className="stroke-ink-subtle/50" strokeWidth="1.8" strokeLinecap="round" />
      <g className="page-scan-lens stroke-accent" strokeWidth="1.8" strokeLinecap="round">
        <circle r="5" className="fill-accent/15" />
        <path d="m3.7 3.7 3.4 3.4" />
      </g>
    </svg>
  );
}
