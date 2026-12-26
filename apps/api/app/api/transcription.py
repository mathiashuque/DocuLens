"""Scanned-page transcription HTTP route: thin dispatch, safe error mapping."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.schemas.transcription import TranscriptionResponse
from app.services.quota import require_anonymous_identity
from app.services.transcription import (
    DocumentNotFoundError,
    ProviderRequestError,
    ProviderUnavailableError,
    transcribe_next_batch,
)

router = APIRouter(prefix="/api/documents")


@router.post("/{document_id}/transcription", response_model=TranscriptionResponse)
async def transcribe_document_route(
    document_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),  # noqa: B008
    quota_identity: str | None = Depends(require_anonymous_identity),
) -> TranscriptionResponse:
    """Transcribe the next few scanned pages. Call again until `status` is no
    longer `ocr_pending`; calling on a finished document is a free no-op."""
    try:
        progress = await transcribe_next_batch(
            document_id, session, quota_identity=quota_identity
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.") from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Transcription provider is unavailable.",
        ) from exc
    except ProviderRequestError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Transcription provider failed to produce a valid result.",
        ) from exc
    return TranscriptionResponse.model_validate(progress)
