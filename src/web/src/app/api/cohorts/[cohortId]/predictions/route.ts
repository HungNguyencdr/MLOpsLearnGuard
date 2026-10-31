import { NextRequest, NextResponse } from "next/server";
import { backendFetch, ApiError } from "@/lib/api";
import { CohortSummaryResponse } from "@/lib/types";


export async function GET(
  request: NextRequest,
  context: { params: Promise<{ cohortId: string }> }
) {
  try {
    const { cohortId } = await context.params;
    const { searchParams } = new URL(request.url);
    const decodedCohortId = decodeURIComponent(cohortId);

    const page = searchParams.get("page") || "1";
    const pageSize = searchParams.get("page_size") || "20";
    const riskOnly = searchParams.get("risk_only") || "false";
    const search = searchParams.get("search") || "";
    const status = searchParams.get("status") || "";
    const sortBy = searchParams.get("sort_by") || "risk_score";
    const sortDir = searchParams.get("sort_dir") || "desc";

    const query = new URLSearchParams({
      page,
      page_size: pageSize,
      risk_only: riskOnly,
      sort_by: sortBy,
      sort_dir: sortDir,
    });
    if (search) query.set("search", search);
    if (status) query.set("status", status);

    const { data, requestId } = await backendFetch<CohortSummaryResponse>(
      `/api/v1/cohorts/${encodeURIComponent(decodedCohortId)}/predictions/summary?${query.toString()}`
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
