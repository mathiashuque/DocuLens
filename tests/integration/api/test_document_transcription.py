"""End-to-end scanned-page transcription with a fake vision provider.

No test here makes a network call or needs credentials.
"""

import asyncio
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta

import pytest
from app.core.anonymous_session import issue_token
from app.main import app
from app.models.document import DocumentPage, DocumentSource
from app.models.quota import AnonymousUsageBucket
from app.services.transcription import CLAIM_LEASE, transcribe_next_batch
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from agent.classification.provider import ProviderMetadata, ProviderRequestError
from agent.grounded_qa.types import CitationCandidate, GroundedAnswerCandidate
from ingestion.page_images import PageImage
from ingestion.providers.fake_transcription import FakeTranscriptionProvider
from ingestion.transcription import PageTranscription
from retrieval.providers.fake_provider import FakeEmbeddingProvider
from tests.support.scanned_pdf import PageKind, build_pdf

SECRET = "integration-public-secret-at-least-thirty-two-bytes"
FAILURE = ProviderRequestError("synthetic", retryable=True)
UsePages = Callable[..., FakeTranscriptionProvider]


@pytest.fixture
def client(
    postgres_url: str, clean_tables: None, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    monkeypatch.setenv("OPENAI_API_KEY", "not-real")
    monkeypatch.setenv("OCR_ENABLED", "true")
    monkeypatch.setattr(
        "app.services.indexing._build_provider",
        lambda settings: FakeEmbeddingProvider(dimension=settings.dimension),
    )
    monkeypatch.setattr(
        "app.services.search.OpenAIEmbeddingProvider",
        lambda **kwargs: FakeEmbeddingProvider(dimension=kwargs["dimension"]),
    )
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def use_pages(monkeypatch: pytest.MonkeyPatch) -> UsePages:
    def install(pages: dict[int, str | Exception] | None = None):
        provider = FakeTranscriptionProvider(pages)
        monkeypatch.setattr(
            "app.services.transcription._build_provider", lambda _settings: provider
        )
        return provider

    return install


@pytest.fixture
def public_mode(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    monkeypatch.setenv("PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("ANONYMOUS_SESSION_SECRET", SECRET)
    return _new_session()


def _new_session() -> dict[str, str]:
    return {"x-doculens-anonymous-session": issue_token(SECRET)}


def _upload(client: TestClient, pages: list[tuple[PageKind, str]]) -> dict:
    response = client.post(
        "/api/documents",
        files={"file": ("scan.pdf", build_pdf(pages), "application/pdf")},
    )
    assert response.status_code == 201
    return response.json()


def _transcribe(client: TestClient, document_id: str, headers=None):
    return client.post(f"/api/documents/{document_id}/transcription", headers=headers)


def _document(client: TestClient, document_id: str) -> dict:
    return client.get(f"/api/documents/{document_id}").json()


def _page_statuses(document: dict) -> list[str]:
    return [page["text_status"] for page in document["pages"]]


def _in_session(postgres_url: str, work):
    """Run `work(session)` against the test database and commit."""

    async def run():
        engine = create_async_engine(postgres_url)
        try:
            async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                result = await work(session)
                await session.commit()
                return result
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _scalar(postgres_url: str, statement):
    async def work(session: AsyncSession):
        return (await session.execute(statement)).scalar_one_or_none()

    return _in_session(postgres_url, work)


def _stored_sources(postgres_url: str) -> int:
    return _scalar(postgres_url, select(func.count()).select_from(DocumentSource))


def _cite(monkeypatch: pytest.MonkeyPatch, page: int, quote: str) -> None:
    """Answer every question by citing `quote` on `page` from the first block."""

    class CitingProvider:
        async def answer(self, *, system_instruction: str, user_content: str):
            chunk_id = user_content.split('chunk_id="')[1].split('"')[0]
            return GroundedAnswerCandidate(
                status="answered",
                answer="Answer.",
                citations=[
                    CitationCandidate(chunk_id=chunk_id, page=page, evidence=quote)
                ],
            ), ProviderMetadata(provider="fake", model="fake")

        async def repair(self, *, system_instruction: str, user_content: str):
            return await self.answer(
                system_instruction=system_instruction, user_content=user_content
            )

    monkeypatch.setattr(
        "app.services.grounded_qa._build_provider", lambda _settings: CitingProvider()
    )


def test_scanned_pdf_is_transcribed_in_batches_indexed_and_cited(
    client: TestClient,
    use_pages: UsePages,
    postgres_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = use_pages({5: "1 Payment\nPayment is due within thirty days."})
    created = _upload(client, [("scan", f"page {n}") for n in range(1, 7)])
    document_id = created["id"]
    assert created["status"] == "ocr_pending"
    assert _page_statuses(created) == ["pending"] * 6
    assert _stored_sources(postgres_url) == 1

    first = _transcribe(client, document_id)
    assert first.status_code == 200
    assert first.json() == {
        "document_id": document_id,
        "status": "ocr_pending",
        "finished_pages": 4,
        "pending_pages": 2,
    }
    early_index = client.post(f"/api/documents/{document_id}/index")
    assert early_index.status_code == 409
    assert early_index.json() == {"detail": "Document is awaiting transcription."}

    last = _transcribe(client, document_id)
    assert last.json()["status"] == "parsed"
    assert last.json()["pending_pages"] == 0
    assert sorted(provider.requested_pages) == [1, 2, 3, 4, 5, 6]
    assert _stored_sources(postgres_url) == 0

    document = _document(client, document_id)
    assert _page_statuses(document) == ["transcribed"] * 6
    assert document["pages"][4]["text"].startswith("1 Payment")
    assert [s["page_start"] for s in document["sections"]] == [5]

    # Finished documents are a free no-op.
    assert _transcribe(client, document_id).json()["status"] == "parsed"
    assert len(provider.requested_pages) == 6

    assert client.post(f"/api/documents/{document_id}/index").status_code == 201
    _cite(monkeypatch, 5, "Payment is due within thirty days.")
    answer = client.post(
        f"/api/documents/{document_id}/questions",
        json={"question": "When is payment due within thirty days?", "top_k": 1},
    ).json()
    assert answer["status"] == "answered"
    assert answer["citations"][0]["page"] == 5
    assert answer["citations"][0]["transcribed"] is True


def test_mixed_pdf_keeps_embedded_text_and_marks_only_scanned_citations(
    client: TestClient, use_pages: UsePages, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = use_pages({2: "The warranty lasts two years."})
    created = _upload(
        client, [("text", "Digital introduction."), ("scan", "x"), ("blank", "")]
    )
    document_id = created["id"]

    assert _transcribe(client, document_id).json()["status"] == "parsed"

    document = _document(client, document_id)
    assert provider.requested_pages == [2]
    assert _page_statuses(document) == ["embedded", "transcribed", "blank"]
    assert document["pages"][0]["text"] == created["pages"][0]["text"]
    assert client.post(f"/api/documents/{document_id}/index").status_code == 201

    for page, quote, transcribed in (
        (1, "Digital introduction.", False),
        (2, "The warranty lasts two years.", True),
    ):
        _cite(monkeypatch, page, quote)
        answer = client.post(
            f"/api/documents/{document_id}/questions", json={"question": quote}
        ).json()
        assert answer["citations"][0]["page"] == page
        assert answer["citations"][0]["transcribed"] is transcribed


def test_failed_page_is_retried_once_then_reported_unread(
    client: TestClient, use_pages: UsePages
) -> None:
    provider = use_pages({2: FAILURE})
    document_id = _upload(client, [("scan", "a"), ("scan", "b")])["id"]

    assert _transcribe(client, document_id).json()["pending_pages"] == 1
    assert _transcribe(client, document_id).json()["status"] == "parsed"

    assert provider.requested_pages == [1, 2, 2]
    document = _document(client, document_id)
    assert _page_statuses(document) == ["transcribed", "unread"]
    assert document["pages"][1]["text"] == ""


def test_outage_is_reported_and_never_invents_text(
    client: TestClient, use_pages: UsePages, postgres_url: str
) -> None:
    use_pages({1: FAILURE, 2: "[illegible]"})
    document_id = _upload(client, [("scan", "a"), ("scan", "b")])["id"]

    assert _transcribe(client, document_id).status_code == 502
    assert _document(client, document_id)["status"] == "ocr_pending"

    final = _transcribe(client, document_id)
    assert final.status_code == 200
    assert final.json()["status"] == "ocr_required"
    document = _document(client, document_id)
    assert _page_statuses(document) == ["unread", "unread"]
    assert [page["text"] for page in document["pages"]] == ["", ""]
    assert client.post(f"/api/documents/{document_id}/index").status_code == 409
    assert _stored_sources(postgres_url) == 0


def test_page_the_model_finds_empty_becomes_blank(
    client: TestClient, use_pages: UsePages
) -> None:
    use_pages({1: "Some text.", 2: "  "})
    document_id = _upload(client, [("scan", "a"), ("scan", "")])["id"]
    _transcribe(client, document_id)

    assert _page_statuses(_document(client, document_id)) == ["transcribed", "blank"]


def test_disabled_ocr_keeps_todays_behavior_and_stores_no_pdf(
    client: TestClient, postgres_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OCR_ENABLED")
    scanned = _upload(client, [("scan", "a")])
    mixed = _upload(client, [("text", "Digital."), ("scan", "b")])

    assert scanned["status"] == "ocr_required"
    assert mixed["status"] == "parsed"
    assert _page_statuses(mixed) == ["embedded", "unread"]
    assert _stored_sources(postgres_url) == 0


def test_ocr_turned_off_midway_is_an_explicit_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    document_id = _upload(client, [("scan", "a")])["id"]
    monkeypatch.setenv("OCR_ENABLED", "false")

    assert _transcribe(client, document_id).status_code == 503


def test_unknown_document_is_404(client: TestClient) -> None:
    assert _transcribe(client, str(uuid.uuid4())).status_code == 404


def test_expired_source_ends_transcription_and_next_upload_purges_it(
    client: TestClient, use_pages: UsePages, postgres_url: str
) -> None:
    provider = use_pages()
    document_id = _upload(client, [("text", "Digital."), ("scan", "a")])["id"]

    async def age(session: AsyncSession) -> None:
        await session.execute(
            update(DocumentSource).values(
                created_at=datetime.now(UTC) - timedelta(hours=49)
            )
        )

    _in_session(postgres_url, age)
    _upload(client, [("scan", "newer upload")])
    assert _stored_sources(postgres_url) == 1

    assert _transcribe(client, document_id).json()["status"] == "parsed"
    assert provider.requested_pages == []
    assert _page_statuses(_document(client, document_id)) == ["embedded", "unread"]


def test_concurrent_requests_never_pay_for_a_page_twice(
    client: TestClient, postgres_url: str
) -> None:
    document_id = uuid.UUID(_upload(client, [("scan", str(n)) for n in range(6)])["id"])

    class SlowProvider(FakeTranscriptionProvider):
        async def transcribe_page(
            self, image: PageImage
        ) -> tuple[PageTranscription, ProviderMetadata]:
            await asyncio.sleep(0.3)
            return await super().transcribe_page(image)

    provider = SlowProvider()

    async def race() -> None:
        engine = create_async_engine(postgres_url)
        sessions = async_sessionmaker(engine, expire_on_commit=False)

        async def attempt() -> None:
            async with sessions() as session:
                await transcribe_next_batch(document_id, session, provider=provider)

        try:
            await asyncio.gather(*(attempt() for _ in range(3)))
        finally:
            await engine.dispose()

    asyncio.run(race())

    assert sorted(provider.requested_pages) == [1, 2, 3, 4, 5, 6]
    assert _document(client, str(document_id))["status"] == "parsed"


def test_interrupted_batch_waits_for_its_lease_then_resumes(
    client: TestClient, use_pages: UsePages, postgres_url: str
) -> None:
    provider = use_pages()
    document_id = _upload(client, [("scan", "a")])["id"]

    def claim(at: datetime, attempts: int) -> None:
        async def work(session: AsyncSession) -> None:
            await session.execute(
                update(DocumentPage).values(
                    transcription_claimed_at=at, transcription_attempts=attempts
                )
            )

        _in_session(postgres_url, work)

    claim(datetime.now(UTC), 1)
    assert _transcribe(client, document_id).json()["pending_pages"] == 1
    assert provider.requested_pages == []

    claim(datetime.now(UTC) - CLAIM_LEASE - timedelta(seconds=1), 1)
    assert _transcribe(client, document_id).json()["status"] == "parsed"
    assert provider.requested_pages == [1]


def test_interrupted_last_attempt_is_not_repeated(
    client: TestClient, use_pages: UsePages, postgres_url: str
) -> None:
    provider = use_pages()
    document_id = _upload(client, [("scan", "a")])["id"]

    async def exhaust(session: AsyncSession) -> None:
        await session.execute(
            update(DocumentPage).values(
                transcription_claimed_at=datetime.now(UTC) - 2 * CLAIM_LEASE,
                transcription_attempts=2,
            )
        )

    _in_session(postgres_url, exhaust)
    assert _transcribe(client, document_id).json()["status"] == "ocr_required"
    assert provider.requested_pages == []


def test_public_mode_requires_a_session(
    client: TestClient, public_mode: dict[str, str]
) -> None:
    document_id = _upload(client, [("scan", "a")])["id"]
    assert _transcribe(client, document_id).status_code == 401


def test_allowance_is_reserved_once_per_document_even_when_pages_fail(
    client: TestClient,
    use_pages: UsePages,
    postgres_url: str,
    public_mode: dict[str, str],
) -> None:
    use_pages({1: FAILURE})
    document_id = _upload(client, [("scan", str(n)) for n in range(6)])["id"]
    while _transcribe(client, document_id, public_mode).json()["pending_pages"]:
        pass

    assert (
        _scalar(
            postgres_url,
            select(func.sum(AnonymousUsageBucket.consumed)).where(
                AnonymousUsageBucket.category == "ocr_page",
                AnonymousUsageBucket.session_digest != "site-wide",
            ),
        )
        == 6
    )


def test_exhausted_allowance_keeps_a_scan_waiting_but_finishes_a_mixed_pdf(
    client: TestClient,
    use_pages: UsePages,
    postgres_url: str,
    public_mode: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_OCR_PAGES_PER_DAY", "2")
    provider = use_pages()
    spent = _upload(client, [("scan", "a"), ("scan", "b")])["id"]
    assert _transcribe(client, spent, public_mode).status_code == 200

    scanned = _upload(client, [("scan", "c")])["id"]
    refused = _transcribe(client, scanned, public_mode)
    assert refused.status_code == 429
    assert refused.json()["category"] == "ocr_page"
    assert refused.json()["retry_at"].endswith("Z")
    assert _document(client, scanned)["status"] == "ocr_pending"
    assert _stored_sources(postgres_url) == 1

    mixed = _upload(client, [("text", "Digital."), ("scan", "d")])["id"]
    assert _transcribe(client, mixed, public_mode).json()["status"] == "parsed"
    assert _page_statuses(_document(client, mixed)) == ["embedded", "unread"]
    assert provider.requested_pages == [1, 2]


def test_document_larger_than_the_daily_limit_does_not_wait_forever(
    client: TestClient,
    use_pages: UsePages,
    public_mode: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_OCR_PAGES_PER_DAY", "1")
    provider = use_pages()
    document_id = _upload(client, [("scan", "a"), ("scan", "b")])["id"]

    result = _transcribe(client, document_id, public_mode)

    assert result.json()["status"] == "ocr_required"
    assert provider.requested_pages == []


def test_site_wide_limit_stops_new_sessions_without_charging_them(
    client: TestClient,
    use_pages: UsePages,
    postgres_url: str,
    public_mode: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_SITE_OCR_PAGES_PER_DAY", "1")
    use_pages()
    first = _upload(client, [("scan", "a")])["id"]
    assert _transcribe(client, first, public_mode).status_code == 200

    second = _upload(client, [("scan", "b")])["id"]
    assert _transcribe(client, second, _new_session()).status_code == 429
    buckets = _scalar(
        postgres_url, select(func.count()).select_from(AnonymousUsageBucket)
    )
    assert buckets == 2  # the first session and the site; none for the second
