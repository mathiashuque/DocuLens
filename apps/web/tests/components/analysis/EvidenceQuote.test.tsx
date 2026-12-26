import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { EvidenceQuote } from "@/components/analysis/EvidenceQuote";

it("shows the full quote as readable text with its page, whatever the highlight is doing", () => {
  render(<EvidenceQuote page={7} quote="Payment is due in thirty days." pageLabel="Page {page}" />);
  expect(screen.getByText("“Payment is due in thirty days.”")).toBeVisible();
  expect(screen.getByText("Page 7")).toBeVisible();
});
