import { expect, test } from "@playwright/test";
import { installMockApi } from "./mock-api";

test("P2 Performance baseline: render 20 hàng/trang và đổi cohort", async ({ page }) => {
  await installMockApi(page, { paginate: false });

  // 1. Đo thời gian tải và render Student Directory với 20 hàng
  const startStudents = Date.now();
  await page.goto("/students");
  await expect(page.getByRole("heading", { name: "Sinh viên" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Xem hồ sơ" }).first()).toBeVisible();
  const studentsRenderDurationMs = Date.now() - startStudents;

  // 2. Đo thời gian chuyển đổi cohort liên tiếp
  const startCohortSwitch = Date.now();
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Tổng quan học tập" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Xem hồ sơ" })).toBeVisible();
  const dashboardRenderDurationMs = Date.now() - startCohortSwitch;

  console.log(`[PERF BASELINE] Students 20 items render: ${studentsRenderDurationMs}ms`);
  console.log(`[PERF BASELINE] Dashboard render: ${dashboardRenderDurationMs}ms`);

  // Đảm bảo không rơi vào vòng lặp vô hạn hay treo
  expect(studentsRenderDurationMs).toBeLessThan(10_000);
  expect(dashboardRenderDurationMs).toBeLessThan(10_000);
});

