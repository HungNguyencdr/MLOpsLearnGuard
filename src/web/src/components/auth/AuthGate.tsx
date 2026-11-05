"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CohortProvider } from "@/context/CohortContext";
import { AppShell } from "@/components/layout/AppShell";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (pathname === "/login") {
      setReady(true);
      return;
    }
    setReady(false);
    let cancelled = false;
    fetch("/api/session", { cache: "no-store" })
      .then((response) => {
        if (cancelled) return;
        if (response.status === 401) {
          router.replace("/login");
          return;
        }
        if (response.status === 403) {
          router.replace("/login?error=forbidden");
          return;
        }
        setReady(true);
      })
      .catch(() => {
        if (!cancelled) setReady(true);
      });
    return () => { cancelled = true; };
  }, [pathname, router]);

  if (!ready && pathname !== "/login") {
    return <main className="p-8 text-sm text-slate-600">Đang xác minh phiên đăng nhập…</main>;
  }
  if (pathname === "/login") return <>{children}</>;
  return <CohortProvider><AppShell>{children}</AppShell></CohortProvider>;
}
