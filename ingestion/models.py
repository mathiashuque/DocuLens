"""Domain models for page-preserving PDF parsing output."""

from typing import Literal

from pydantic import BaseModel

ParsedDocumentStatus = Literal["parsed", "ocr_required"]

# Where a page's text comes from, or why it has none:
# embedded: the PDF's own text; blank: nothing on the page to read;
# pending: a scan waiting for transcription; transcribed: read from the page
# image by a model; unread: a scan whose text could not be obtained.
PageTextStatus = Literal["embedded", "blank", "pending", "transcribed", "unread"]


class DocumentPage(BaseModel):
    page_number: int
    text: str
    text_status: PageTextStatus = "embedded"


class ParsedDocument(BaseModel):
    status: ParsedDocumentStatus
    page_count: int
    pages: list[DocumentPage]
