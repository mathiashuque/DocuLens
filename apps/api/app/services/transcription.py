"""Transcription of a document's scanned pages, a few pages per request.

Each request claims pages in a short transaction, calls the provider with no
transaction open, and stores the outcome in a second transaction. Finished
pages therefore survive a restart, and a claim that was never completed is
taken over once its lease expires.
"""

import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import TranscriptionSettings, load_transcription_settings
from app.db.transcription_repository import TranscriptionRepository
from app.models.document import Document, DocumentPage
from app.services.quota import QuotaExceededError, reserve_transcription_pages
from ingestion.models import DocumentPage as ParsedPage
from ingestion.page_images import PageImage, render_page_images
from ingestion.providers.openai_transcription import OpenAITranscriptionProvider
from ingestion.sections import detect_sections
from ingestion.transcription import (
    IllegiblePageError,
    ProviderRequestError,
    ProviderUnavailableError,
    TranscriptionProvider,
    clean_transcription,
)

__all__ = [
    "DocumentNotFoundError",
    "ProviderRequestError",
    "ProviderUnavailableError",
    "TranscriptionProgress",
    "transcribe_next_batch",
]

BATCH_PAGES = 4
MAX_ATTEMPTS = 2
# Longer than one batch can take (rendering plus the provider timeout).
CLAIM_LEASE = timedelta(seconds=90)

READABLE_STATUSES = frozenset({"embedded", "transcribed"})


class DocumentNotFoundError(Exception):
    """No document exists for the given ID."""


@dataclass(frozen=True)
class TranscriptionProgress:
    document_id: uuid.UUID
    status: str
    finished_pages: int
    pending_pages: int


def _build_provider(settings: TranscriptionSettings) -> TranscriptionProvider:
    if not settings.enabled or not settings.api_key:
        raise ProviderUnavailableError("Transcription provider is not configured.")
    return OpenAITranscriptionProvider(
        api_key=settings.api_key,
        model=settings.model,
        timeout_seconds=settings.timeout_seconds,
        max_output_tokens=settings.max_output_tokens,
        reasoning_effort=settings.reasoning_effort,
    )


def _pending(document: Document) -> list[DocumentPage]:
    return [page for page in document.pages if page.text_status == "pending"]


def _progress(document: Document) -> TranscriptionProgress:
    return TranscriptionProgress(
        document_id=document.id,
        status=document.status,
        finished_pages=sum(
            page.text_status != "pending" and page.transcription_attempts > 0
            for page in document.pages
        ),
        pending_pages=len(_pending(document)),
    )


def _is_claimed(page: DocumentPage, now: datetime) -> bool:
    claimed_at = page.transcription_claimed_at
    return claimed_at is not None and claimed_at > now - CLAIM_LEASE


async def _finish(document: Document, repository: TranscriptionRepository) -> None:
    """Close transcription: give up on pages still pending, settle the
    document's status, detect sections over the final text, drop the PDF."""
    for page in _pending(document):
        page.text_status = "unread"
        page.transcription_claimed_at = None
    readable = any(
        page.text_status in READABLE_STATUSES and page.text.strip()
        for page in document.pages
    )
    document.status = "parsed" if readable else "ocr_required"
    if readable:
        repository.add_sections(
            document.id,
            detect_sections(
                [
                    ParsedPage(page_number=page.page_number, text=page.text)
                    for page in document.pages
                ]
            ),
        )
    await repository.delete_source(document.id)


async def _transcribe(
    provider: TranscriptionProvider, image: PageImage | None
) -> str | None:
    """Return the page's text ("" when it has none), or None on failure."""
    if image is None:
        return None
    try:
        result, _ = await provider.transcribe_page(image)
        return clean_transcription(result.text)
    except (ProviderRequestError, IllegiblePageError):
        return None


def _record(page: DocumentPage, text: str | None) -> None:
    page.transcription_claimed_at = None
    if text is None:
        if page.transcription_attempts >= MAX_ATTEMPTS:
            page.text_status = "unread"
    elif text:
        page.text = text
        page.text_status = "transcribed"
    else:
        page.text_status = "blank"


async def transcribe_next_batch(
    document_id: uuid.UUID,
    session: AsyncSession,
    *,
    provider: TranscriptionProvider | None = None,
    quota_identity: str | None = None,
    now: datetime | None = None,
) -> TranscriptionProgress:
    """Transcribe up to `BATCH_PAGES` pending pages and report progress.

    The first call reserves the daily allowance for every pending page. When it
    does not fit, a document that is readable without its scans finishes with
    those pages `unread`; otherwise `QuotaExceededError` leaves it waiting.
    Raises `ProviderRequestError` when no page of the batch succeeded and
    some can still be retried, so callers do not burn retries on an outage.
    """
    current = now or datetime.now(UTC)
    repository = TranscriptionRepository(session)
    document = await repository.lock_document(document_id)
    if document is None:
        raise DocumentNotFoundError(str(document_id))
    if document.status != "ocr_pending":
        return _progress(document)

    active_provider = provider or _build_provider(load_transcription_settings())

    pdf = await repository.get_source(document_id)
    if pdf is None:  # expired: see SOURCE_RETENTION
        await _finish(document, repository)
        await session.commit()
        return _progress(document)

    free = [page for page in _pending(document) if not _is_claimed(page, current)]
    for page in free:
        if page.transcription_attempts >= MAX_ATTEMPTS:  # interrupted last attempt
            page.text_status = "unread"
    if not _pending(document):
        await _finish(document, repository)
        await session.commit()
        return _progress(document)

    batch = sorted(
        (page for page in free if page.text_status == "pending"),
        key=lambda page: (page.transcription_attempts, page.page_number),
    )[:BATCH_PAGES]
    if not batch:  # another request is working on the remaining pages
        await session.commit()
        return _progress(document)

    if not any(page.transcription_attempts for page in document.pages):
        try:
            await reserve_transcription_pages(
                session, quota_identity, len(_pending(document)), now=current
            )
        except QuotaExceededError as exc:
            readable = any(page.text_status == "embedded" for page in document.pages)
            if not readable and exc.retry_at is not None:
                raise
            await _finish(document, repository)
            await session.commit()
            return _progress(document)

    for page in batch:
        page.transcription_attempts += 1
        page.transcription_claimed_at = current
    numbers = [page.page_number for page in batch]
    await session.commit()

    images = render_page_images(pdf, numbers)
    texts = await asyncio.gather(
        *(_transcribe(active_provider, images[number]) for number in numbers)
    )

    document = await repository.lock_document(document_id)
    if document is None:
        raise DocumentNotFoundError(str(document_id))
    outcome = dict(zip(numbers, texts, strict=True))
    for page in _pending(document):
        if page.page_number not in outcome:
            continue
        text = outcome[page.page_number]
        # A failure counts only while this request still holds the claim; after
        # the lease, another attempt may be running and must decide the page.
        if text is not None or page.transcription_claimed_at == current:
            _record(page, text)
    if document.status == "ocr_pending" and not _pending(document):
        await _finish(document, repository)
    await session.commit()

    if document.status == "ocr_pending" and all(text is None for text in texts):
        raise ProviderRequestError("No page could be transcribed.", retryable=True)
    return _progress(document)
