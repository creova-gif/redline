import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

/**
 * POST proxy: browser Submission doc → engine /v1/submissions.
 * Server-side so REDLINE_API_URL never ships to the client.
 */
export async function POST(req: Request) {
  const body = await req.text();
  const res = await fetch(`${API}/v1/submissions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Actor": req.headers.get("x-actor") ?? "web:candidate",
    },
    body,
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
