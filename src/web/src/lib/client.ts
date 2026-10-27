export class ClientApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly requestId?: string,
  ) {
    super(message);
  }
}

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, cache: "no-store" });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ClientApiError(
      body.detail || body.error || `Không thể tải dữ liệu (${response.status})`,
      response.status,
      response.headers.get("x-request-id") || body.requestId,
    );
  }
  return response.json() as Promise<T>;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ClientApiError) {
    return `${error.message}${error.requestId ? ` · Mã yêu cầu: ${error.requestId}` : ""}`;
  }
  return error instanceof Error ? error.message : "Không thể kết nối máy chủ.";
}
