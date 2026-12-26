import { NextResponse, type NextRequest } from "next/server";

import { anonymousHeader, anonymousSessionFor, applyAnonymousCookie } from "@/lib/anonymous-session";
import { BackendConfigError, getBackendBaseUrl } from "@/lib/backend-config";
import { parseTranscriptionResponseForDocument } from "@/lib/question-schema";

export const runtime = "nodejs";
export const maxDuration = 150;

// One batch is a few page images plus a provider call of up to 40 seconds,
// and a sleeping API can take about a minute to start.
const REQUEST_TIMEOUT_MS = 120_000;

type RouteContext = { params: Promise<{ documentId: string }> };

function safeError(status: number, error: string, message: string) {
  return NextResponse.json({ error, message }, { status });
}

/**
 * Same-origin proxy that transcribes the next few scanned pages. The browser
 * calls it repeatedly and shows its own localized copy for each error kind.
 */
export async function POST(request: NextRequest, { params }: RouteContext) {
  const { documentId } = await params;
  let anonymousSession: ReturnType<typeof anonymousSessionFor>;
  try {
    anonymousSession = anonymousSessionFor(request);
  } catch {
    return safeError(502, "server_configuration", "Usage protection is not configured.");
  }
  let baseUrl: string;
  try {
    baseUrl = getBackendBaseUrl();
  } catch (error) {
    if (error instanceof BackendConfigError) {
      return safeError(502, "server_configuration", "The transcription service is not configured.");
    }
    throw error;
  }

  let response: Response;
  let body: unknown;
  try {
    response = await fetch(`${baseUrl}/api/documents/${encodeURIComponent(documentId)}/transcription`, {
      method: "POST",
      headers: anonymousHeader(anonymousSession),
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    body = await response.json();
  } catch {
    return safeError(502, "unavailable", "The transcription service is currently unavailable.");
  }

  if (response.status === 200) {
    const parsed = parseTranscriptionResponseForDocument(documentId, body);
    return parsed.success
      ? applyAnonymousCookie(NextResponse.json(parsed.data), anonymousSession)
      : safeError(502, "malformed_response", "The transcription service returned an unexpected response.");
  }
  if (response.status === 429) {
    const retryAt = body && typeof body === "object" && "retry_at" in body ? body.retry_at : null;
    return applyAnonymousCookie(
      NextResponse.json(
        {
          error: "transcription_limit",
          message: "The daily allowance for scanned pages is used up.",
          retry_at: typeof retryAt === "string" ? retryAt : null,
        },
        { status: 429 }
      ),
      anonymousSession
    );
  }
  if (response.status === 404) return safeError(404, "not_found", "Document not found.");
  if (response.status === 503) return safeError(503, "provider_unavailable", "Transcription is currently unavailable.");
  if (response.status === 502) return safeError(502, "provider_invalid", "The scanned pages could not be transcribed.");
  return safeError(502, "unavailable", "The transcription service returned an unexpected error.");
}
