import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({ authenticated: true, role: "advisor", mode: "token" });
}
