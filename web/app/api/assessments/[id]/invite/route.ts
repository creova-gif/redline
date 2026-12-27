import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * POST proxy: mint a candidate invite → engine
 * /v1/assessments/{id}/invite. Returns {token, path} once — the
 * plaintext rlc_ is meant to be shown once; only its hash persists.
 */
export async function POST(
  _req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const { id } = await params;
  const res = await fetch(`${API}/v1/assessments/${id}/invite`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
    },
    body: "{}",
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
