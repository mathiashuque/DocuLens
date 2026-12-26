# Scanned-page transcription design

Status: approved 2026-12-26.

**Intent.** Scanned PDF pages become usable for grounded Q&A, with correct page
citations, and the reader is told when a quote comes from an automatic
transcription. Citation validation can only compare such a quote with the
transcription, never with the original scan.

**Non-goals.** Restyling the web app, OCR for `/api/documents/parse`, repairing
broken embedded text layers, showing the page image, and the 4.5 MB upload limit
on Vercel (separate work).

## Approaches

1. **Batches requested by the browser after upload (chosen).** Finished pages
   survive a restart, only failed pages are retried, and no request is long.
2. Everything inside the upload request. Less code, but a timeout loses paid work.
3. A background task in the API process. A Render restart kills it silently.

## Behavior

- A page is sent when it has no text but has drawn content, or has fewer than 50
  non-space characters and images covering more than half of it. Blank pages are
  never sent. Other pages keep their embedded text.
- Page `text_status`: `embedded`, `blank`, `pending`, `transcribed`, `unread`.
- Document `status` gains `ocr_pending`. It ends as `parsed` when at least one page
  is readable, otherwise `ocr_required`.
- `POST /api/documents/{id}/transcription` handles up to 4 pages and returns progress.
- Each page gets 2 attempts, then becomes `unread`. Truncated output is a failure.
  A page that is entirely `[illegible]` is a failure.
- Indexing and analysis wait until transcription ends.
- Each citation carries `transcribed`. The UI shows a notice in English and Spanish
  and lists the pages without readable text.

## Limits

- In public demo mode: 40 pages per session per day and 300 per day site-wide,
  reserved for the whole document before the first model call, never refunded.
- Allowance used up: a fully scanned PDF waits for the reset; a mixed PDF continues
  with its scanned pages `unread`.
- Images that would decode to more than 160 MB are not rendered.

## Storage and rollout

- `document_sources` holds the PDF only while pages are pending. It is deleted when
  transcription ends. Sources older than 48 hours are deleted at the next upload.
- `OCR_ENABLED` is false by default. Run migration 0009 before deploying the API.
- Default model `gpt-5.6-luna`, 150 dpi. Real-model runs are manual and opt-in.
