import { NextResponse } from "next/server";
import { backendFetch, ApiError } from "@/lib/api";
import { CohortInfo } from "@/lib/types";


export async function GET() {
  try {
    const { data, requestId } = await backendFetch<{ items: CohortInfo[]; count: number }>("/api/v1/cohorts");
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
