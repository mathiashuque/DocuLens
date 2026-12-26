import { EvidenceQuote } from "@/components/analysis/EvidenceQuote";
import { StaggerGroup, StaggerItem } from "@/components/motion/primitives";
import type { Dictionary } from "@/lib/i18n/dictionary";
import { interpolate } from "@/lib/i18n/interpolate";
import type { QuestionCitation } from "@/lib/question-schema";

const FIRST_MARK_MS = 450;
const MARK_STEP_MS = 350;
const MAX_MARK_STEPS = 4;

/**
 * Always-visible "Sources" region grouping an answer's citations. Kept
 * non-collapsible: evidence is a product invariant, not decorative metadata,
 * and an always-expanded list keeps it discoverable without adding a
 * disclosure control (and its own accessible-state tests) that this scope
 * does not need.
 */
export function EvidenceGroup({
  citations,
  dict,
}: {
  citations: readonly QuestionCitation[];
  dict: Dictionary["questions"];
}) {
  if (!citations.length) return null;

  return (
    <div className="mt-3 flex flex-col gap-2 border-t border-hairline pt-3">
      <p className="text-xs font-semibold tracking-wide text-ink-subtle uppercase">{dict.sourcesLabel}</p>
      <StaggerGroup as="ul" className="flex flex-col gap-3" aria-label={dict.evidenceCitationsAriaLabel}>
        {citations.map((citation, index) => (
          <StaggerItem as="li" key={`${citation.chunk_id}-${index}`} className="list-none">
            <p className="text-xs font-medium text-ink-subtle">
              {interpolate(dict.citationLabel, { index: index + 1 })}
              {citation.transcribed ? ` · ${dict.transcribedLabel}` : null}
            </p>
            <EvidenceQuote
              page={citation.page}
              quote={citation.evidence}
              pageLabel={dict.evidencePageLabel}
              markDelayMs={FIRST_MARK_MS + Math.min(index, MAX_MARK_STEPS) * MARK_STEP_MS}
            />
          </StaggerItem>
        ))}
      </StaggerGroup>
      {citations.some((citation) => citation.transcribed) ? (
        <p className="text-xs text-ink-subtle">{dict.transcribedNotice}</p>
      ) : null}
    </div>
  );
}
