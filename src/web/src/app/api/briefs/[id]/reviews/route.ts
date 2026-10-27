import { NextRequest, NextResponse } from "next/server";
import { backendFetch, ApiError } from "@/lib/api";


export async function POST(
  request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const body = await request.json();

    const { data, requestId } = await backendFetch<{ review_id: string; decision: string; version: number }>(
      `/api/v1/advisor-briefs/${encodeURIComponent(id)}/reviews`,
      {
        method: "POST",
        body: JSON.stringify(body),
      }
    );

    return NextResponse.json(data, {
      status: 201,
      headers: { "x-request-id": requestId },
    });
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      return NextResponse.json(
        {
          error: error.code,
          detail: error.detail,
          requestId: error.requestId,
          current_version: error.currentVersion,
        },
        { status: error.status, headers: { "x-request-id": error.requestId || "" } }
      );
    }
    return NextResponse.json({ error: "internal_error", detail: error instanceof Error ? error.message : String(error) }, { status: 500 });
  }
}
