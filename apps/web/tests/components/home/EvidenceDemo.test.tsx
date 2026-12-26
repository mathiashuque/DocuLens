import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EvidenceDemo } from "@/components/home/EvidenceDemo";

describe("EvidenceDemo", () => {
  it("keeps the whole exchange in the document, hidden from assistive tech", () => {
    const { container } = render(
      <EvidenceDemo question="Can we leave early?" quote="sixty days’ notice" answer="Yes, with notice." pageLabel="Page 12" />
    );

    expect(screen.getByText("Can we leave early?")).toBeInTheDocument();
    expect(screen.getByText(/sixty days’ notice/)).toBeInTheDocument();
    expect(screen.getByText("Yes, with notice.")).toBeInTheDocument();
    expect(screen.getAllByText("Page 12").length).toBeGreaterThan(0);
    expect(container.firstElementChild).toHaveAttribute("aria-hidden", "true");
  });
});
