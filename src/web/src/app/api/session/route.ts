import { NextResponse } from "next/server";
import { auth, currentAuthMode } from "@/auth";
import { ApiError, backendFetch } from "@/lib/api";

export async function GET() {
  const mode = currentAuthMode();
  if (mode === "oidc") {
    const session = await auth();
    if (!session) return NextResponse.json({ authenticated: false }, { status: 401 });
  }
  try {
    const { data } = await backendFetch<{ subject: string; role: string }>("/api/v1/auth/whoami");
    return NextResponse.json({ authenticated: true, role: data.role, mode });
  } catch (error) {
    const status = error instanceof ApiError ? error.status : 503;
    return NextResponse.json({ authenticated: false }, { status, headers: { "cache-control": "no-store" } });
  }
}
