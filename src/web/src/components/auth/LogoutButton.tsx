"use client";

import { useEffect, useState } from "react";
import { logout } from "@/app/actions/auth";

export function LogoutButton() {
  const [enabled, setEnabled] = useState(false);
  useEffect(() => {
    fetch("/api/session", { cache: "no-store" })
      .then(async (response) => {
        const session = await response.json();
        setEnabled(response.ok && session.mode === "oidc");
      })
      .catch(() => setEnabled(false));
  }, []);
  if (!enabled) return null;
  return <form action={logout} className="mb-3"><button type="submit" className="text-sm text-slate-600 underline">Đăng xuất</button></form>;
}
