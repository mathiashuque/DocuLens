"""Page-preserving PDF text extraction using PyMuPDF."""

from typing import cast

import pymupdf

from ingestion.errors import (
    EncryptedDocumentError,
    MalformedDocumentError,
    PageLimitExceededError,
)
from ingestion.models import (
    DocumentPage,
    PageTextStatus,
    ParsedDocument,
    ParsedDocumentStatus,
)

PDF_SIGNATURE = b"%PDF-"

# A scan often carries a few embedded characters (a page stamp, a scanner
# watermark). Below this many non-space characters, a page mostly covered by
# images is still treated as a scan.
MIN_EMBEDDED_CHARS = 50
SCAN_IMAGE_COVERAGE = 0.5


def has_pdf_signature(data: bytes) -> bool:
    return data.startswith(PDF_SIGNATURE)


def _image_coverage(page: pymupdf.Page) -> float:
    page_area = abs(page.rect)
    if not page_area:
        return 0.0
    covered = sum(
        abs(pymupdf.Rect(image["bbox"]) & page.rect) for image in page.get_image_info()
    )
    return float(covered / page_area)


def _text_status(page: pymupdf.Page, text: str) -> PageTextStatus:
    if not text:
        # `get_bboxlog` lists everything the page draws, images included.
        return "pending" if page.get_bboxlog() else "blank"
    if (
        len("".join(text.split())) < MIN_EMBEDDED_CHARS
        and _image_coverage(page) > SCAN_IMAGE_COVERAGE
    ):
        return "pending"
    return "embedded"


def _parse_page(page: pymupdf.Page, page_number: int) -> DocumentPage:
    text = page.get_text().strip()
    return DocumentPage(
        page_number=page_number, text=text, text_status=_text_status(page, text)
    )


def parse_pdf(data: bytes, *, max_pages: int) -> ParsedDocument:
    """Extract text page by page, preserving physical page numbers.

    Raises MalformedDocumentError, EncryptedDocumentError, or
    PageLimitExceededError for expected, safe-to-report failures.
    """
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise MalformedDocumentError("The file could not be read as a PDF.") from exc

    try:
        if document.is_encrypted:
            raise EncryptedDocumentError("The PDF is password-protected.")

        page_count = document.page_count
        if page_count > max_pages:
            raise PageLimitExceededError(page_count, max_pages)

        pages = [
            _parse_page(document.load_page(index), index + 1)
            for index in range(page_count)
        ]
    finally:
        document.close()

    status = "parsed" if any(page.text for page in pages) else "ocr_required"
    return ParsedDocument(
        status=cast(ParsedDocumentStatus, status), page_count=page_count, pages=pages
    )
