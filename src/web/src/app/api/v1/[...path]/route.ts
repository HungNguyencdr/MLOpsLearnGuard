import { NextRequest, NextResponse } from "next/server";
import { backendAccessToken } from "@/auth";

export const dynamic = "force-dynamic";

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const apiBase = process.env.LEARNGUARD_API_URL || "http://127.0.0.1:5000";
  const search = request.nextUrl.search;
  const targetUrl = `${apiBase}/api/v1/${path.join("/")}${search}`;

  const headers = new Headers(request.headers);
  headers.delete("host");

  try {
    const token = await backendAccessToken();
    if (token && !headers.has("authorization")) {
      headers.set("authorization", `Bearer ${token}`);
    }
  } catch {
    // Không có token, backend local/dev sẽ tự động nhận diện
  }

  const method = request.method.toUpperCase();
  const body = method === "GET" || method === "HEAD" ? undefined : await request.blob();

  try {
    const res = await fetch(targetUrl, {
      method,
      headers,
      body,
      cache: "no-store",
    });

    const responseHeaders = new Headers(res.headers);
    responseHeaders.delete("content-encoding");

    return new Response(res.body, {
      status: res.status,
      statusText: res.statusText,
      headers: responseHeaders,
    });
  } catch (error: unknown) {
    return NextResponse.json(
      { error: "gateway_error", detail: error instanceof Error ? error.message : String(error) },
      { status: 502 }
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
export const PATCH = proxy;

