import { render, screen } from "@testing-library/react";
import { beforeAll, expect, it } from "vitest";

import { EvidenceDemo } from "@/components/home/EvidenceDemo";
import { mockPrefersReducedMotion } from "../../test-utils/reduced-motion";

// In its own file because Motion reads the preference once per module registry
// (see tests/components/motion/primitives-reduced-motion.test.tsx).
beforeAll(() => {
  mockPrefersReducedMotion(true);
});

it("shows the finished exchange at once under prefers-reduced-motion: reduce", () => {
  const { container } = render(
    <EvidenceDemo question="Can we leave early?" quote="sixty days’ notice" answer="Yes, with notice." pageLabel="Page 12" />
  );

  for (const text of ["Can we leave early?", "Yes, with notice."]) {
    expect(screen.getByText(text).closest("[style*='opacity: 0']")).toBeNull();
  }
  expect(screen.getByText(/sixty days’ notice/).style.backgroundSize).toBe("100% 100%");
  expect(container.querySelector<HTMLElement>(".absolute.inset-0")?.style.transform).toBe(
    "translateX(82%) translateY(74%)"
  );
});
