import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import en from "@/lib/i18n/dictionaries/en";
import es from "@/lib/i18n/dictionaries/es";
import { prepareQuestionAnswering } from "@/lib/question-actions";

const ID = "5c68e652-ab9d-442d-a5b3-d24b015155ad";
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
const pendingIndex = () => json(409, { error: "transcription_pending", message: "x" });
const progress = (status: string, finished: number, pending: number) =>
  json(200, { document_id: ID, status, finished_pages: finished, pending_pages: pending });

describe("prepareQuestionAnswering with scanned pages", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  it("transcribes batch after batch, reports progress, then indexes", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(pendingIndex())
      .mockResolvedValueOnce(progress("ocr_pending", 4, 2))
      .mockResolvedValueOnce(progress("parsed", 6, 0))
      .mockResolvedValueOnce(json(201, { document_id: ID, status: "completed" }));
    vi.stubGlobal("fetch", fetchMock);
    const onProgress = vi.fn();

    expect(await prepareQuestionAnswering(ID, en.errors, "en", onProgress)).toEqual({ ok: true, data: undefined });
    expect(onProgress.mock.calls).toEqual([[{ finished: 4, total: 6 }]]);
    expect(fetchMock.mock.calls.map(([url]) => url.split("/").at(-1))).toEqual(["index", "transcription", "transcription", "index"]);
  });

  it("waits between polls and gives up when another request never finishes", async () => {
    const fetchMock = vi.fn(async (url: string) => url.endsWith("/index") ? pendingIndex() : progress("ocr_pending", 0, 2));
    vi.stubGlobal("fetch", fetchMock);

    const result = prepareQuestionAnswering(ID, en.errors, "en");
    await vi.advanceTimersByTimeAsync(10_000);
    expect(fetchMock.mock.calls.length).toBeLessThan(8);
    await vi.advanceTimersByTimeAsync(300_000);
    expect(await result).toMatchObject({ ok: false, kind: "unavailable" });
  });

  it("localizes the allowance and failure messages", async () => {
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(pendingIndex())
      .mockResolvedValueOnce(json(429, { error: "transcription_limit", message: "English", retry_at: "2026-12-27T00:00:00Z" }))
      .mockResolvedValueOnce(pendingIndex())
      .mockResolvedValueOnce(json(502, { error: "provider_invalid", message: "English" })));

    const limited = await prepareQuestionAnswering(ID, es.errors, "es");
    expect(limited).toMatchObject({ ok: false, kind: "transcription_limit" });
    expect(!limited.ok && limited.message).toMatch(/^El cupo de hoy.*Se restablece/);
    expect(await prepareQuestionAnswering(ID, es.errors, "es")).toEqual({
      ok: false, kind: "provider_invalid", message: es.errors.transcriptionFailed,
    });
  });
});
