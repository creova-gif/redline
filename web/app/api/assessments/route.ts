import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

/**
 * GET proxy: list engine assessments (pilot demo pick-up).
 * Production auth/scoping lands with the real gateway — this route is
 * the demo path only.
 */
export async function GET() {
  const res = await fetch(`${API}/v1/assessments`, { cache: "no-store" });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
