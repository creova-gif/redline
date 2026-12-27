import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * GET proxy: shared proposal library → engine /v1/proposals.
 * The key is held server-side; the engine returns the library to any
 * valid scope (tenants browse it to assign). Flaws are included —
 * employers are the assessment's audience.
 */
export async function GET() {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const res = await fetch(`${API}/v1/proposals`, {
    cache: "no-store",
    headers: { "X-Api-Key": API_KEY },
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
