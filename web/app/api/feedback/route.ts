import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

/**
 * POST proxy: {source, body} → engine /v1/feedback. Open by design —
 * candidates and visitors hold no credential; the upstream binds a
 * tenant only when a key is presented (the proxy carries none).
 */
export async function POST(req: Request) {
  let body: { source?: string; body?: string };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "invalid JSON" }, { status: 400 });
  }
  if (!body.source || !body.body) {
    return NextResponse.json(
      { error: "missing source or body" },
      { status: 400 },
    );
  }
  try {
    const res = await fetch(`${API}/v1/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: body.source, body: body.body }),
    });
    const payload = await res.json();
    return NextResponse.json(payload, { status: res.status });
  } catch {
    return NextResponse.json(
      { error: "feedback service unavailable" },
      { status: 502 },
    );
  }
}
