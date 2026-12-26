# Scanned-page transcription implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Transcribe scanned PDF pages in bounded batches and cite them honestly.
**Architecture:** The parser labels each page. Upload stores the PDF when pages are pending. A transcription service claims pages under a row lock, calls the provider without holding a transaction, and finalizes the document.
**Tech stack:** PyMuPDF, FastAPI, SQLAlchemy/Alembic, OpenAI Responses API, Next.js, Zod.
**Spec:** `docs/superpowers/specs/2026-12-26-scanned-page-transcription-design.md`

## Global constraints

- No network calls in tests. No real provider call without the user's approval.
- Do not read `.env`. Do not commit or push unless asked.
- Small frontend edits only; every string in English and Spanish.
- PyMuPDF is not thread-safe: never render or parse outside the event-loop thread.

## Review focus

- Two tabs transcribe the same document: no page is paid for twice.
- The API restarts mid-batch: the page is reclaimed after its lease.
- The site-wide cap refuses a request: the session allowance is not consumed.
- The model returns NUL characters or truncated output: no crash, no partial text.
- A user refreshes the document page while transcription is pending: work resumes.

## Tasks

- [x] **1. Page detection and rendering.** `ingestion/models.py` (`PageTextStatus`, `DocumentPage.text_status`), `ingestion/pdf_parser.py`, new `ingestion/page_images.py` (`render_page_images(data: bytes, page_numbers: list[int]) -> dict[int, PageImage | None]`; `None` means not renderable). Tests: `tests/unit/ingestion/test_pdf_parser.py`, `test_page_images.py`.
- [x] **2. Provider.** `agent/llm/structured_openai.py` (content parts, `request_options`, worker thread, incomplete output), new `ingestion/transcription.py` (`PageTranscription`, `TranscriptionProvider.transcribe_page(image)`, prompt, `clean_transcription`), `ingestion/providers/{fake,openai}_provider.py`. Tests: `tests/unit/ingestion/test_transcription*.py`, `tests/unit/agent/llm/`.
- [x] **3. Persistence and quotas.** Migration `0009`, `app/models/document.py`, `app/models/quota.py`, `app/db/transcription_repository.py`, `app/core/config.py` (`TranscriptionSettings`), `app/services/quota.py` (`reserve_transcription_pages`). Tests: migration round trip, quota atomicity.
- [x] **4. Service and endpoint.** `app/services/transcription.py` (`transcribe_next_batch(...) -> TranscriptionProgress`), `app/api/transcription.py`, `document_persistence.py`, and the gates in `indexing.py` and `classification.py`. Tests: `tests/integration/api/test_document_transcription.py`.
- [x] **5. Citation provenance.** `ValidatedCitation.transcribed`, `CitationResponse.transcribed`. Tests: citation validation and QA service.
- [x] **6. Web.** Schemas, transcription proxy route, loop in `lib/question-actions.ts`, notices in `DocumentHeader` and `EvidenceGroup`, progress text. Tests beside the existing ones.
- [x] **7. Evaluation and docs.** `evals/transcription_eval.py`, `evals/datasets/transcription_v1.json`, README, `.env.example`, `compose.yaml`, `render.yaml`, `docs/`.
- [x] **8. Verification.** All backend and frontend checks, plus a scanned and a mixed PDF through the running app with fake providers.
