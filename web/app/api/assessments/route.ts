import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * GET proxy: list this deployment's assessments (pilot demo pick-up).
 * The API key is held server-side; the engine scopes the response to
 * the key's tenant — no other tenant's rows are reachable.
 */
export async function GET() {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const res = await fetch(`${API}/v1/assessments`, {
    cache: "no-store",
    headers: { "X-Api-Key": API_KEY },
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
