// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));
import { POST } from "@/app/api/documents/[documentId]/transcription/route";

const ID = "5c68e652-ab9d-442d-a5b3-d24b015155ad";
const upstream = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
const call = (fetchMock: ReturnType<typeof vi.fn>) => {
  vi.stubGlobal("fetch", fetchMock);
  return POST(new NextRequest(`http://localhost/api/documents/${ID}/transcription`, { method: "POST" }), {
    params: Promise.resolve({ documentId: ID }),
  });
};

describe("transcription proxy", () => {
  beforeEach(() => vi.stubEnv("DOCULENS_API_BASE_URL", "http://api.test"));
  afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

  it("returns validated progress and forwards the anonymous session", async () => {
    vi.stubEnv("PUBLIC_DEMO_MODE", "true");
    vi.stubEnv("ANONYMOUS_SESSION_SECRET", "s".repeat(32));
    const body = { document_id: ID, status: "ocr_pending", finished_pages: 4, pending_pages: 2 };
    const fetchMock = vi.fn().mockResolvedValue(upstream(200, { ...body, extra: "dropped" }));

    const result = await call(fetchMock);

    expect(await result.json()).toEqual(body);
    expect(fetchMock.mock.calls[0][0]).toBe(`http://api.test/api/documents/${ID}/transcription`);
    expect(fetchMock.mock.calls[0][1].headers).toHaveProperty("x-doculens-anonymous-session");
    expect(result.cookies.get("doculens_anonymous_session")).toBeDefined();
  });

  it.each([
    [429, "transcription_limit"],
    [404, "not_found"],
    [503, "provider_unavailable"],
    [502, "provider_invalid"],
    [500, "unavailable"],
  ])("maps upstream %i to %s", async (status, error) => {
    const result = await call(vi.fn().mockResolvedValue(upstream(status, { detail: "internal", retry_at: "2026-12-27T00:00:00Z" })));
    const body = await result.json();
    expect(body.error).toBe(error);
    expect(JSON.stringify(body)).not.toContain("internal");
  });

  it("rejects malformed success and reports an unreachable API", async () => {
    const malformed = await call(vi.fn().mockResolvedValue(upstream(200, { document_id: "nope" })));
    expect((await malformed.json()).error).toBe("malformed_response");
    const down = await call(vi.fn().mockRejectedValue(new Error("down")));
    expect((await down.json()).error).toBe("unavailable");
  });
});
