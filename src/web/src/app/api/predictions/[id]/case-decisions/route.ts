import { NextRequest, NextResponse } from "next/server";
import { backendFetch, ApiError } from "@/lib/api";
import { CaseDecision } from "@/lib/types";


export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const { data, requestId } = await backendFetch<{ items: CaseDecision[] }>(
      `/api/v1/risk-predictions/${encodeURIComponent(id)}/case-decisions`
    );
    return NextResponse.json(data, {
      headers: { "x-request-id": requestId },
    });
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      return NextResponse.json(
        { error: error.code, detail: error.detail, requestId: error.requestId },
        { status: error.status, headers: { "x-request-id": error.requestId || "" } }
      );
    }
    return NextResponse.json({ error: "internal_error", detail: error instanceof Error ? error.message : String(error) }, { status: 500 });
  }
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const body = await request.json();

    const { data, requestId } = await backendFetch<{ decision_id: string; disposition: string }>(
      `/api/v1/risk-predictions/${encodeURIComponent(id)}/case-decisions`,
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
        { error: error.code, detail: error.detail, requestId: error.requestId },
        { status: error.status, headers: { "x-request-id": error.requestId || "" } }
      );
    }
    return NextResponse.json({ error: "internal_error", detail: error instanceof Error ? error.message : String(error) }, { status: 500 });
  }
}
