import Link from "next/link";
import { currentAuthMode } from "@/auth";

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const params = await searchParams;
  const mode = currentAuthMode();
  const href = mode === "oidc" ? "/api/auth/signin/organization" : "/dashboard";
  const label = mode === "oidc" ? "Tiếp tục với tài khoản tổ chức" : "Tiếp tục chế độ local";
  return (
    <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center px-6">
      <h1 className="text-2xl font-semibold">Đăng nhập LearnGuard</h1>
      <p className="mt-3 text-sm text-slate-600">Dùng tài khoản tổ chức để truy cập không gian cố vấn.</p>
      {params.error ? <p role="alert" className="mt-3 text-sm text-red-700">Đăng nhập thất bại. Hãy thử lại hoặc liên hệ quản trị viên.</p> : null}
      <Link className="mt-6 inline-flex w-fit rounded bg-slate-900 px-4 py-2 text-white" href={href}>{label}</Link>
    </main>
  );
}
