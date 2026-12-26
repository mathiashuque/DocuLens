"""Upload -> parse -> hash -> persist orchestration and document retrieval.

Keeps HTTP status-code mapping out of this module: it raises typed errors
that the route maps to responses, mirroring `document_parsing`.
"""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import UploadSettings, load_transcription_settings
from app.db.repository import DocumentRepository
from app.db.transcription_repository import TranscriptionRepository
from app.models.document import Document
from app.services.document_parsing import read_and_parse_pdf
from ingestion.models import DocumentPage
from ingestion.sections import detect_sections

# An abandoned upload must not keep the user's PDF indefinitely.
SOURCE_RETENTION = timedelta(hours=48)


class DocumentNotFoundError(Exception):
    """No document exists for the given ID."""


def _without_pending(pages: list[DocumentPage]) -> list[DocumentPage]:
    return [
        page.model_copy(update={"text_status": "unread"})
        if page.text_status == "pending"
        else page
        for page in pages
    ]


async def create_document(
    upload: UploadFile, settings: UploadSettings, session: AsyncSession
) -> Document:
    """Persist one upload.

    When transcription is enabled and the PDF has scanned pages, the document
    starts as `ocr_pending` and its PDF is kept until those pages are read.
    Sections are then detected once, at the end, over the complete text.
    """
    filename, data, parsed = await read_and_parse_pdf(upload, settings)
    content_hash = hashlib.sha256(data).hexdigest()
    repository = DocumentRepository(session)
    awaits_transcription = load_transcription_settings().enabled and any(
        page.text_status == "pending" for page in parsed.pages
    )
    if not awaits_transcription:
        pages = _without_pending(parsed.pages)
        return await repository.create(
            filename=filename,
            content_hash=content_hash,
            status=parsed.status,
            pages=pages,
            sections=detect_sections(pages),
        )

    document = await repository.create(
        filename=filename,
        content_hash=content_hash,
        status="ocr_pending",
        pages=parsed.pages,
    )
    transcriptions = TranscriptionRepository(session)
    await transcriptions.delete_sources_before(datetime.now(UTC) - SOURCE_RETENTION)
    transcriptions.add_source(document.id, data)
    await session.flush()
    return document


async def get_document(document_id: uuid.UUID, session: AsyncSession) -> Document:
    repository = DocumentRepository(session)
    document = await repository.get(document_id)
    if document is None:
        raise DocumentNotFoundError(str(document_id))
    return document
