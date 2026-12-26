"""Scanned-page transcription progress contract."""

import uuid

from pydantic import BaseModel, ConfigDict

from app.schemas.document import DocumentStatus


class TranscriptionResponse(BaseModel):
    """Counts cover only the pages that needed transcription."""

    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    status: DocumentStatus
    finished_pages: int
    pending_pages: int
