"use client";

import { motion, useInView, useReducedMotion, type Transition, type Variants } from "motion/react";
import { useRef, useState } from "react";

const EASE = [0.16, 1, 0.3, 1] as const;

function enter(delay: number): Variants {
  return {
    before: { opacity: 0, y: 10 },
    after: { opacity: 1, y: 0, transition: { duration: 0.4, delay, ease: EASE } },
  };
}

/*
 * The timeline, in seconds: question 0.2, lens reads down the page 0.7-2.3,
 * lens and highlighter cross the quote together 2.3-3.1, answer 3.2, source 3.6.
 *
 * The lens sits in a layer the size of the page, so its percentages are
 * positions on the page rather than multiples of its own size.
 */
const question = enter(0.2);
const answer = enter(3.2);
const source = enter(3.6);

const LENS_TRANSITION: Transition = {
  delay: 0.7,
  duration: 2.7,
  times: [0, 0.15, 0.32, 0.46, 0.6, 0.88, 1],
  ease: "easeInOut",
};

const lens: Variants = {
  before: { opacity: 0, x: "6%", y: "2%" },
  after: {
    opacity: [0, 1, 1, 1, 1, 1, 1],
    x: ["6%", "62%", "10%", "58%", "2%", "74%", "82%"],
    y: ["2%", "6%", "16%", "24%", "42%", "50%", "74%"],
    transition: LENS_TRANSITION,
  },
};

/** Where the lens ends up, for reduced motion: `initial={false}` would
 * otherwise settle on the first keyframe of each list. */
const restingLens: Variants = {
  after: { opacity: 1, x: "82%", y: "74%", transition: { duration: 0 } },
};

const highlight: Variants = {
  before: { backgroundSize: "0% 100%" },
  after: { backgroundSize: "100% 100%", transition: { duration: 0.8, delay: 2.3, ease: "easeInOut" } },
};

function TextLine({ width }: { width: string }) {
  return <div className="h-1.5 rounded-full bg-ink-subtle/25" style={{ width }} />;
}

/**
 * The product in one picture: a question goes in, the lens finds the passage,
 * the passage is marked, and the answer cites its page. Plays once when it
 * comes into view and then holds its last frame; pointing at it plays it
 * again. Never loops, so it needs no pause control. Every element is laid out
 * from the start and only fades or moves, so nothing around it shifts.
 *
 * Under reduced motion only the last frame shows. The server can't know that
 * preference, hence `suppressHydrationWarning` (see `motion/primitives.tsx`).
 *
 * Decorative and invented: not a screenshot of a real document, and it shows
 * no confidence score because the product has none.
 */
export function EvidenceDemo({
  question: questionText,
  quote,
  answer: answerText,
  pageLabel,
}: {
  question: string;
  quote: string;
  answer: string;
  pageLabel: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.5 });
  const reduceMotion = useReducedMotion();
  const [run, setRun] = useState(0);
  const finishedRef = useRef(false);

  function replay() {
    if (reduceMotion || !finishedRef.current) return;
    finishedRef.current = false;
    setRun((current) => current + 1);
  }

  return (
    <div
      ref={ref}
      aria-hidden="true"
      onPointerEnter={(event) => {
        if (event.pointerType === "mouse") replay();
      }}
      // Clipped because the lens layer travels past the card's edge.
      className="overflow-hidden rounded-card border border-hairline bg-surface p-5 shadow-card"
    >
      <motion.div
        key={run}
        className="flex flex-col gap-4"
        initial={reduceMotion ? false : "before"}
        animate={inView || reduceMotion ? "after" : "before"}
      >
        <motion.div
          suppressHydrationWarning
          variants={question}
          className="ml-auto max-w-[85%] rounded-card bg-accent-solid px-3.5 py-2 text-xs leading-5 text-white"
        >
          {questionText}
        </motion.div>

        <div className="relative mx-3 flex flex-col gap-2.5 rounded-md border border-hairline bg-surface-muted px-5 pt-5 pb-3">
          <TextLine width="92%" />
          <TextLine width="100%" />
          <TextLine width="64%" />
          <p className="py-1 text-[0.8125rem] leading-6 text-ink">
            <motion.span suppressHydrationWarning variants={highlight} className="evidence-mark">
              {quote}
            </motion.span>
          </p>
          <TextLine width="96%" />
          <TextLine width="78%" />
          <p className="pt-1 text-center text-[11px] text-ink-subtle">{pageLabel}</p>

          <motion.div
            suppressHydrationWarning
            variants={reduceMotion ? restingLens : lens}
            className="pointer-events-none absolute inset-0"
          >
            <svg viewBox="0 0 48 48" width="48" height="48" fill="none" strokeLinecap="round" className="stroke-accent">
              <circle cx="19" cy="19" r="16" strokeWidth="2.5" className="fill-accent/10" />
              <path d="m31 31 12 12" strokeWidth="4.5" />
            </svg>
          </motion.div>
        </div>

        <div className="flex items-start gap-2.5">
          <motion.span
            suppressHydrationWarning
            variants={answer}
            className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent-soft text-[10px] font-semibold text-accent-strong"
          >
            DL
          </motion.span>
          <div className="min-w-0">
            <motion.p suppressHydrationWarning variants={answer} className="text-sm leading-6 text-ink">
              {answerText}
            </motion.p>
            <motion.p
              suppressHydrationWarning
              variants={source}
              onAnimationComplete={() => {
                if (inView) finishedRef.current = true;
              }}
              className="mt-1.5 w-fit rounded-chip bg-accent-soft px-2 py-0.5 text-[11px] font-medium text-accent-strong"
            >
              {pageLabel}
            </motion.p>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
