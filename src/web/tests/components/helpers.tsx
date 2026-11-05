import type { ReactNode } from "react";
import { render } from "@testing-library/react";
import { vi } from "vitest";
import { CohortProvider } from "../../src/context/CohortContext";

export type ApiHandler = (url: string, method: string, body: unknown) => Response | Promise<Response>;

export function mockFetch(handler: ApiHandler) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
    return handler(String(input), init?.method || "GET", body);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function renderWithCohort(children: ReactNode) {
  return render(<CohortProvider>{children}</CohortProvider>);
}
