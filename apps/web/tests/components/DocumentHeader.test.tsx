import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DocumentHeader } from "@/components/DocumentHeader";
import en from "@/lib/i18n/dictionaries/en";
import es from "@/lib/i18n/dictionaries/es";
import type { Document } from "@/lib/document-schema";

function baseDocument(overrides: Partial<Document> = {}): Document {
  return {
    id: "5c68e652-ab9d-442d-a5b3-d24b015155ad",
    filename: "contract.pdf",
    content_hash: "a".repeat(64),
    status: "parsed",
    page_count: 3,
    created_at: "2026-08-29T12:34:56+00:00",
    pages: [],
    sections: [],
    ...overrides,
  };
}

describe("DocumentHeader", () => {
  it("renders the filename and status", () => {
    render(<DocumentHeader document={baseDocument()} dict={en} />);

    expect(screen.getByRole("heading", { name: "contract.pdf" })).toBeInTheDocument();
    expect(screen.getByText("Parsed")).toBeInTheDocument();
  });

  it("does not duplicate the global brand's back-to-upload link", () => {
    render(<DocumentHeader document={baseDocument()} dict={en} />);

    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("does not render page counts or upload timestamps", () => {
    render(<DocumentHeader document={baseDocument()} dict={en} />);

    expect(screen.queryByText(/Pages:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Uploaded:/)).not.toBeInTheDocument();
  });

  it("shows an OCR-required alert when the document has no usable text", () => {
    render(<DocumentHeader document={baseDocument({ status: "ocr_required" })} dict={en} />);

    expect(screen.getByRole("alert")).toHaveTextContent("No usable text");
  });

  it("shows no alert for a normally parsed document", () => {
    render(<DocumentHeader document={baseDocument()} dict={en} />);

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("lists transcribed and unread pages, and stays quiet about ordinary ones", () => {
    const pages: Document["pages"] = [
      { page_number: 1, text: "a", text_status: "embedded" },
      { page_number: 2, text: "b", text_status: "transcribed" },
      { page_number: 3, text: "c", text_status: "transcribed" },
      { page_number: 4, text: "", text_status: "blank" },
      { page_number: 5, text: "", text_status: "unread" },
    ];
    const { rerender } = render(<DocumentHeader document={baseDocument({ pages })} dict={en} />);
    expect(screen.getByText(/automatic transcription: 2–3\./)).toBeInTheDocument();
    expect(screen.getByText(/no text could be read.*: 5\./)).toBeInTheDocument();

    rerender(<DocumentHeader document={baseDocument({ pages })} dict={es} />);
    expect(screen.getByText(/transcripción automática: 2–3\./)).toBeInTheDocument();
    expect(screen.getByText(/no se pudo leer texto.*: 5\./)).toBeInTheDocument();

    rerender(<DocumentHeader document={baseDocument({ pages: [pages[0], pages[3]] })} dict={en} />);
    expect(screen.queryByText(/transcription/)).not.toBeInTheDocument();
  });
});
