import { NextRequest, NextResponse } from "next/server";
import { backendFetch, ApiError } from "@/lib/api";
import { AdvisorBrief } from "@/lib/types";


export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const { data, requestId } = await backendFetch<AdvisorBrief>(
      `/api/v1/risk-predictions/${encodeURIComponent(id)}/advisor-briefs`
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
  _request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const { data, requestId } = await backendFetch<AdvisorBrief>(
      `/api/v1/risk-predictions/${encodeURIComponent(id)}/advisor-briefs`,
      {
        method: "POST",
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
