"""Query boundary for scanned-page transcription state and its temporary PDFs."""

import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.repository import build_sections
from app.models.document import Document, DocumentSource
from ingestion.sections import SectionCandidate


class TranscriptionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def lock_document(self, document_id: uuid.UUID) -> Document | None:
        """Load a document and its pages, locked until the transaction ends, so
        concurrent requests cannot claim the same pages."""
        statement = (
            select(Document)
            .where(Document.id == document_id)
            .options(selectinload(Document.pages))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    def add_source(self, document_id: uuid.UUID, pdf: bytes) -> None:
        self._session.add(DocumentSource(document_id=document_id, pdf=pdf))

    async def get_source(self, document_id: uuid.UUID) -> bytes | None:
        statement = select(DocumentSource.pdf).where(
            DocumentSource.document_id == document_id
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def delete_source(self, document_id: uuid.UUID) -> None:
        await self._session.execute(
            delete(DocumentSource).where(DocumentSource.document_id == document_id)
        )

    async def delete_sources_before(self, cutoff: datetime) -> None:
        await self._session.execute(
            delete(DocumentSource).where(DocumentSource.created_at < cutoff)
        )

    def add_sections(
        self, document_id: uuid.UUID, candidates: list[SectionCandidate]
    ) -> None:
        sections = build_sections(candidates)
        for section in sections:
            section.document_id = document_id
        self._session.add_all(sections)
