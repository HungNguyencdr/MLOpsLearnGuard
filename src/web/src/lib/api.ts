import { ApiClientError } from "./types";

export class ApiError extends Error {
  status: number;
  code: string;
  detail?: string;
  requestId?: string;
  currentVersion?: number;

  constructor(payload: ApiClientError) {
    super(payload.detail || payload.error || `Lỗi API mã ${payload.status}`);
    this.name = "ApiError";
    this.status = payload.status;
    this.code = payload.error;
    this.detail = payload.detail;
    this.requestId = payload.requestId;
    this.currentVersion = payload.current_version;
  }
}

const API_BASE = (process.env.LEARNGUARD_API_URL || "http://127.0.0.1:5000").replace(/\/$/, "");
const API_TOKEN = process.env.LEARNGUARD_API_TOKEN;

function requireApiToken(): string {
  if (!API_TOKEN || API_TOKEN.length < 32 || API_TOKEN.startsWith("change-me")) {
    throw new Error("LEARNGUARD_API_TOKEN must be set to a secret of at least 32 characters");
  }
  return API_TOKEN;
}

export async function backendFetch<T>(
  path: string,
  init?: RequestInit & { timeoutMs?: number }
): Promise<{ data: T; requestId: string }> {
  const timeoutMs = init?.timeoutMs || 10000;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const url = `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;

  const headers = new Headers(init?.headers || {});
  headers.set("Authorization", `Bearer ${requireApiToken()}`);
  if (!headers.has("Content-Type") && init?.body) {
    headers.set("Content-Type", "application/json");
  }

  try {
    const res = await fetch(url, {
      ...init,
      headers,
      signal: controller.signal,
      cache: "no-store",
    });

    const requestId = res.headers.get("x-request-id") || res.headers.get("X-Request-ID") || "";

    if (!res.ok) {
      let body: { detail?: string; error?: string; current_version?: number } = {};
      try {
        body = await res.json();
      } catch {
        body = { error: res.statusText };
      }

      const statusMap: Record<number, string> = {
        400: "Yêu cầu không đúng định dạng (400)",
        401: "Xác thực không hợp lệ hoặc thiếu quyền truy cập (401)",
        403: "Không có quyền thực hiện thao tác này (403)",
        404: "Không tìm thấy tài nguyên yêu cầu (404)",
        409: "Xung đột phiên bản dữ liệu (409) - Bản ghi đã có thay đổi mới",
        422: "Dữ liệu không đáp ứng quy tắc nghiệp vụ (422)",
        503: "Cơ sở dữ liệu hoặc dịch vụ LearnGuard tạm thời gián đoạn (503)",
      };

      const errorMsg = body.detail || body.error || statusMap[res.status] || `Lỗi máy chủ (${res.status})`;

      throw new ApiError({
        status: res.status,
        error: body.error || `HTTP_${res.status}`,
        detail: errorMsg,
        requestId,
        current_version: body.current_version,
      });
    }

    const data = (await res.json()) as T;
    return { data, requestId };
  } catch (err: unknown) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof Error && err.name === "AbortError") {
      throw new ApiError({
        status: 504,
        error: "timeout",
        detail: `Hết thời gian chờ phản hồi từ API backend (${timeoutMs}ms)`,
      });
    }
    throw new ApiError({
      status: 500,
      error: "network_error",
      detail: "Không kết nối được tới dịch vụ LearnGuard.",
    });
  } finally {
    clearTimeout(timer);
  }
}
