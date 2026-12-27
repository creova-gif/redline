import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * POST proxy: browser Submission doc → engine /v1/submissions.
 * Server-side so REDLINE_API_URL and the tenant API key never ship to
 * the client. The key binds this deployment to one tenant; the engine
 * API rejects any body tenant_id that doesn't match it.
 */
export async function POST(req: Request) {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const body = await req.text();
  const res = await fetch(`${API}/v1/submissions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
      "X-Actor": req.headers.get("x-actor") ?? "web:candidate",
    },
    body,
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
