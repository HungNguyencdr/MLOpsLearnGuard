import type { Metadata } from "next";
import "./globals.css";
import { CohortProvider } from "@/context/CohortContext";
import { AppShell } from "@/components/layout/AppShell";

export const metadata: Metadata = {
  title: "LearnGuard · Hệ thống Cố vấn Học tập",
  description:
    "Không gian làm việc cố vấn học tập: Phân tích rủi ro học tập, xem xét bằng chứng SHAP, duyệt advisor brief và ra quyết định can thiệp hỗ trợ sinh viên tại ngày cutoff 27.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="vi">
      <body>
        <CohortProvider>
          <AppShell>{children}</AppShell>
        </CohortProvider>
      </body>
    </html>
  );
}
