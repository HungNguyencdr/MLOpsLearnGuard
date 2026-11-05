import { afterEach, describe, expect, it, vi } from "vitest";
import { backendFetch } from "../../src/lib/api";
import { requestJson } from "../../src/lib/client";
import { jsonResponse } from "../fixtures/learnguard";

vi.mock("server-only", () => ({}));

vi.mock("@/auth", () => ({
  assertSameOrigin: vi.fn(),
  backendAccessToken: vi.fn(async () => "test-token"),
}));

afterEach(() => vi.useRealTimers());

describe("API error boundary", () => {
  it.each([401, 404, 503])("trả mã lỗi HTTP %s cho UI", async (status) => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse({ detail: `API error ${status}` }, status)));
    await expect(requestJson("/api/cohorts")).rejects.toMatchObject({ status, message: `API error ${status}` });
  });

  it("hết hạn request backend thành 504 không phải dữ liệu rỗng", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn((_url: string, init: RequestInit) => new Promise((_resolve, reject) => {
      init.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
    })));
    const pending = backendFetch("/api/v1/cohorts", { timeoutMs: 100 });
    const result = pending.catch((error: unknown) => error);
    await vi.advanceTimersByTimeAsync(100);
    const error = await result;
    expect(error).toMatchObject({ status: 504, code: "timeout" });
  });

  it("network reject trả lỗi kết nối, không phải response rỗng", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("Failed to fetch"); }));
    await expect(requestJson("/api/cohorts")).rejects.toMatchObject({ message: "Failed to fetch" });
  });
});
