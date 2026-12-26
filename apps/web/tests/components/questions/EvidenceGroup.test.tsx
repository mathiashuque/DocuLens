import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EvidenceGroup } from "@/components/questions/EvidenceGroup";
import en from "@/lib/i18n/dictionaries/en";
import es from "@/lib/i18n/dictionaries/es";

const digital = { chunk_id: "1a5501f3-425d-4d34-b7e2-7db61e37351e", page: 1, evidence: "Digital quote." };
const scanned = { chunk_id: "2a5501f3-425d-4d34-b7e2-7db61e37351e", page: 2, evidence: "Scanned quote.", transcribed: true };

describe("EvidenceGroup", () => {
  it("marks only the quotes that come from a transcription, in both languages", () => {
    const { rerender } = render(<EvidenceGroup citations={[digital, scanned]} dict={en.questions} />);
    const items = screen.getAllByRole("listitem");
    expect(items[0]).not.toHaveTextContent("automatic transcription");
    expect(items[1]).toHaveTextContent("Citation 2 · automatic transcription");
    expect(screen.getByText(/may contain errors/)).toBeInTheDocument();

    rerender(<EvidenceGroup citations={[digital, scanned]} dict={es.questions} />);
    expect(screen.getAllByRole("listitem")[1]).toHaveTextContent("transcripción automática");
    expect(screen.getByText(/pueden contener errores/)).toBeInTheDocument();
  });

  it("shows no transcription notice for embedded text", () => {
    render(<EvidenceGroup citations={[digital]} dict={en.questions} />);
    expect(screen.queryByText(/may contain errors/)).not.toBeInTheDocument();
  });
});
