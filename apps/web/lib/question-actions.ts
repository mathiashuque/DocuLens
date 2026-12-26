import type { Dictionary } from "./i18n/dictionary";
import { interpolate } from "./i18n/interpolate";
import { FORMATTING_LOCALE, type Locale } from "./i18n/locales";
import {
  parseIndexResponseForDocument,
  parseQuestionResponseForDocument,
  parseTranscriptionResponseForDocument,
  questionRequestSchema,
  type QuestionResponse,
} from "./question-schema";

export type QuestionFailureKind =
  | "missing_index"
  | "incompatible_index"
  | "ineligible_document"
  | "invalid_question"
  | "not_found"
  | "provider_unavailable"
  | "provider_invalid"
  | "server_configuration"
  | "malformed_response"
  | "quota_exceeded"
  | "transcription_pending"
  | "transcription_limit"
  | "unavailable";

export type TranscriptionProgress = { finished: number; total: number };

// How long to wait before asking again while another request (a second tab, or
// one interrupted by a restart) holds the remaining pages, and when to give up.
const TRANSCRIPTION_POLL_MS = 3_000;
const MAX_IDLE_POLLS = 60;

export type QuestionActionResult<T> =
  | { ok: true; data: T }
  | { ok: false; kind: QuestionFailureKind; message: string };

function messageFrom(body: unknown): string | undefined {
  if (body && typeof body === "object" && "message" in body) {
    const message = (body as { message?: unknown }).message;
    if (typeof message === "string" && message.trim()) return message;
  }
  return undefined;
}

function messageWithReset(body: unknown, dict: Dictionary["errors"], locale: Locale): string | undefined {
  const message = messageFrom(body);
  if (!message || !body || typeof body !== "object" || !("retry_at" in body)) return message;
  const retryAt = (body as { retry_at?: unknown }).retry_at;
  if (typeof retryAt !== "string") return message;
  const reset = new Date(retryAt);
  if (Number.isNaN(reset.getTime())) return message;
  const time = new Intl.DateTimeFormat(FORMATTING_LOCALE[locale], { dateStyle: "medium", timeStyle: "short" }).format(
    reset
  );
  return `${message}${interpolate(dict.resetSuffix, { time })}`;
}

async function readBody(response: Response): Promise<unknown | undefined> {
  const text = await response.text();
  if (!text) return undefined;
  return JSON.parse(text) as unknown;
}

function failureFromResponse(
  response: Response,
  body: unknown,
  dict: Dictionary["errors"],
  locale: Locale
): QuestionActionResult<never> {
  const error = body && typeof body === "object" && "error" in body
    ? (body as { error?: unknown }).error
    : undefined;
  const knownKinds: QuestionFailureKind[] = [
    "missing_index", "incompatible_index", "ineligible_document", "invalid_question",
    "not_found", "provider_unavailable", "provider_invalid", "server_configuration",
    "malformed_response", "quota_exceeded", "transcription_pending",
    "transcription_limit", "unavailable",
  ];
  const kind = typeof error === "string" && knownKinds.includes(error as QuestionFailureKind)
    ? error as QuestionFailureKind
    : "unavailable";
  return {
    ok: false,
    kind,
    message:
      messageWithReset(body, dict, locale) ??
      (response.status === 422 ? dict.validQuestionRetry : dict.qaUnavailable),
  };
}

function transcriptionFailure(
  response: Response,
  body: unknown,
  dict: Dictionary["errors"],
  locale: Locale
): QuestionActionResult<never> {
  const failure = failureFromResponse(response, body, dict, locale);
  if (failure.ok) return failure;
  if (failure.kind === "transcription_limit") {
    const retryAt = body && typeof body === "object" && "retry_at" in body ? body.retry_at : null;
    const message = messageWithReset({ message: dict.transcriptionLimit, retry_at: retryAt }, dict, locale);
    return { ...failure, message: message ?? dict.transcriptionLimit };
  }
  return { ...failure, message: dict.transcriptionFailed };
}

/** Requests batches until no scanned page is pending. Finished pages are kept
 * by the API, so calling this again after a failure resumes the work. */
async function transcribeScannedPages(
  documentId: string,
  dict: Dictionary["errors"],
  locale: Locale,
  onProgress?: (progress: TranscriptionProgress) => void
): Promise<QuestionActionResult<undefined>> {
  let previousPending = -1;
  let idlePolls = 0;
  while (idlePolls < MAX_IDLE_POLLS) {
    let response: Response;
    let body: unknown;
    try {
      response = await fetch(`/api/documents/${encodeURIComponent(documentId)}/transcription`, { method: "POST" });
      body = await readBody(response);
    } catch {
      return { ok: false, kind: "unavailable", message: dict.transcriptionFailed };
    }
    if (!response.ok) return transcriptionFailure(response, body, dict, locale);
    const parsed = parseTranscriptionResponseForDocument(documentId, body);
    if (!parsed.success) return { ok: false, kind: "malformed_response", message: dict.malformedResponse };

    const { status, finished_pages: finished, pending_pages: pending } = parsed.data;
    if (status === "ocr_required") {
      return { ok: false, kind: "ineligible_document", message: dict.noReadableText };
    }
    if (status === "parsed") return { ok: true, data: undefined };

    onProgress?.({ finished, total: finished + pending });
    if (pending === previousPending) {
      idlePolls += 1;
      await new Promise((resolve) => setTimeout(resolve, TRANSCRIPTION_POLL_MS));
    } else {
      idlePolls = 0;
    }
    previousPending = pending;
  }
  return { ok: false, kind: "unavailable", message: dict.transcriptionFailed };
}

/**
 * Makes a document ready for questions: reads its scanned pages first when the
 * API reports they are pending, then indexes it. Both steps are idempotent.
 */
export async function prepareQuestionAnswering(
  documentId: string,
  dict: Dictionary["errors"],
  locale: Locale,
  onTranscription?: (progress: TranscriptionProgress) => void
): Promise<QuestionActionResult<undefined>> {
  const indexed = await indexDocument(documentId, dict, locale);
  if (indexed.ok || indexed.kind !== "transcription_pending") return indexed;
  const transcribed = await transcribeScannedPages(documentId, dict, locale, onTranscription);
  return transcribed.ok ? indexDocument(documentId, dict, locale) : transcribed;
}

async function indexDocument(
  documentId: string,
  dict: Dictionary["errors"],
  locale: Locale
): Promise<QuestionActionResult<undefined>> {
  let response: Response;
  try {
    response = await fetch(`/api/documents/${encodeURIComponent(documentId)}/index`, { method: "POST" });
  } catch {
    return { ok: false, kind: "unavailable", message: dict.networkUnavailable };
  }

  let body: unknown;
  try {
    body = await readBody(response);
  } catch {
    return { ok: false, kind: "malformed_response", message: dict.malformedResponse };
  }
  if (response.status === 200 || response.status === 201) {
    return parseIndexResponseForDocument(documentId, body).success
      ? { ok: true, data: undefined }
      : { ok: false, kind: "malformed_response", message: dict.malformedResponse };
  }
  return failureFromResponse(response, body, dict, locale);
}

export async function askDocumentQuestion(
  documentId: string,
  question: string,
  dict: Dictionary["errors"],
  locale: Locale
): Promise<QuestionActionResult<QuestionResponse>> {
  const request = questionRequestSchema.safeParse({ question });
  if (!request.success) {
    return { ok: false, kind: "invalid_question", message: dict.invalidQuestion };
  }

  let response: Response;
  try {
    response = await fetch(`/api/documents/${encodeURIComponent(documentId)}/questions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(request.data),
    });
  } catch {
    return { ok: false, kind: "unavailable", message: dict.networkUnavailable };
  }

  let body: unknown;
  try {
    body = await readBody(response);
  } catch {
    return { ok: false, kind: "malformed_response", message: dict.malformedResponse };
  }
  if (response.ok) {
    const parsed = parseQuestionResponseForDocument(documentId, body);
    return parsed.success
      ? { ok: true, data: parsed.data }
      : { ok: false, kind: "malformed_response", message: dict.malformedResponse };
  }
  return failureFromResponse(response, body, dict, locale);
}
