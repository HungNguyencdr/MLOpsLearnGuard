import type { Page } from "@playwright/test";
import type { AdvisorBrief, AdvisorReview, PredictionSummaryItem } from "../../src/lib/types";
import {
  brief,
  cohort,
  insufficientPrediction,
  lowRiskPrediction,
  prediction,
  summary,
  summaryItem,
} from "../fixtures/learnguard";

export interface MockOptions {
  noBrief?: boolean;
  cohortFailureOnce?: boolean;
  summaryFailureOnce?: boolean;
  emptySummary?: boolean;
  reviewFailure?: 409 | 422 | 503;
  networkRejectOnReview?: boolean;
  paginate?: boolean;
}

const session = {
  authenticated: true,
  user: { id: "advisor-1", name: "Cố vấn", role: "advisor" },
};

export async function installMockApi(page: Page, options: MockOptions = {}) {
  let currentBrief: AdvisorBrief | null = options.noBrief ? null : structuredClone(brief);
  let cohortFailed = false;
  let summaryFailed = false;
  let reviewFailed = false;
  const calls: Array<{ method: string; path: string; body: unknown }> = [];
  const unhandled: string[] = [];

  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = decodeURIComponent(url.pathname);
    const method = request.method();
    const body = request.postDataJSON() as unknown;
    calls.push({ method, path, body });
    const fulfill = async (payload: unknown, status = 200) => {
      await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(payload) });
    };

    if (method === "GET" && path === "/api/session") {
      await fulfill(session);
      return;
    }

    if (method === "GET" && path === "/api/cohorts") {
      if (options.cohortFailureOnce && !cohortFailed) {
        cohortFailed = true;
        await fulfill({ detail: "Cohort API unavailable" }, 503);
      } else {
        await fulfill({ items: [cohort] });
      }
      return;
    }

    if (method === "GET" && path === `/api/cohorts/${cohort.cohort_id}/predictions`) {
      if (options.summaryFailureOnce && !summaryFailed) {
        summaryFailed = true;
        await fulfill({ detail: "Summary timeout" }, 504);
        return;
      }
      const all: PredictionSummaryItem[] = options.emptySummary
        ? []
        : [summaryItem(prediction), summaryItem(lowRiskPrediction), summaryItem(insufficientPrediction)];
      const search = url.searchParams.get("search");
      const status = url.searchParams.get("status");
      const riskOnly = url.searchParams.get("risk_only") === "true";
      const sortBy = url.searchParams.get("sort_by") || "risk_score";
      const sortDir = url.searchParams.get("sort_dir") || "desc";
      const filtered = all
        .filter((item) => !search || item.student_key.id_student.includes(search))
        .filter((item) => !status || item.status === status)
        .filter((item) => !riskOnly || item.predicted_label === 1)
        .sort((a, b) => {
          const left = sortBy === "id_student" ? a.student_key.id_student : a.risk_score ?? -1;
          const right = sortBy === "id_student" ? b.student_key.id_student : b.risk_score ?? -1;
          const result = left < right ? -1 : left > right ? 1 : 0;
          return sortDir === "asc" ? result : -result;
        });
      const pageNumber = Number(url.searchParams.get("page") || "1");
      const pageSize = Number(url.searchParams.get("page_size") || "20");
      const items = options.paginate && pageNumber === 2 ? [summaryItem(lowRiskPrediction)] : filtered.slice(0, pageSize);
      await fulfill({
        ...summary(items),
        total: options.paginate ? 21 : filtered.length,
        page: pageNumber,
        page_size: pageSize,
        total_pages: options.paginate ? 2 : Math.max(1, Math.ceil(filtered.length / pageSize)),
      });
      return;
    }

    if (method === "GET" && path === "/api/predictions/pred-1") {
      await fulfill(prediction);
      return;
    }
    if (method === "GET" && path === "/api/predictions/pred-2") {
      await fulfill(lowRiskPrediction);
      return;
    }
    if (method === "GET" && path === "/api/predictions/pred-3") {
      await fulfill(insufficientPrediction);
      return;
    }
    if (path === "/api/predictions/pred-1/brief") {
      if (method === "GET") {
        await fulfill(currentBrief || { detail: "Chưa có brief" }, currentBrief ? 200 : 404);
        return;
      }
      if (method === "POST") {
        currentBrief = structuredClone(brief);
        await fulfill(currentBrief, 201);
        return;
      }
    }
    if (method === "POST" && path === "/api/briefs/brief-1/reviews") {
      if (options.networkRejectOnReview) {
        await route.abort("failed");
        return;
      }
      if (options.reviewFailure && !reviewFailed) {
        reviewFailed = true;
        if (options.reviewFailure === 409 && currentBrief) currentBrief.version += 1;
        await fulfill({ detail: `Review error ${options.reviewFailure}` }, options.reviewFailure);
        return;
      }
      if (!currentBrief) {
        await fulfill({ detail: "Chưa có brief" }, 404);
        return;
      }
      const payload = body as { base_version: number; decision: AdvisorReview["decision"]; reason: string; edited_text: string | null };
      if (payload.base_version !== currentBrief.version) {
        await fulfill({ detail: "Version conflict" }, 409);
        return;
      }
      currentBrief = {
        ...currentBrief,
        version: currentBrief.version + 1,
        revised_text: payload.decision === "edit" ? payload.edited_text : currentBrief.revised_text,
        latest_review: { decision: payload.decision, reason: payload.reason },
      };
      await fulfill(currentBrief, 201);
      return;
    }
    if (method === "GET" && path === "/api/predictions/pred-1/case-decisions") {
      await fulfill({ items: [] });
      return;
    }
    if (method === "GET" && path === "/api/predictions/pred-1/interventions") {
      await fulfill({ items: [] });
      return;
    }

    unhandled.push(`${method} ${path}`);
    await fulfill({ detail: "Missing Mock API fixture" }, 599);
  });

  return { calls, unhandled, getBrief: () => currentBrief };
}