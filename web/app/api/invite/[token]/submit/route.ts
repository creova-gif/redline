import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

/**
 * POST proxy: candidate Submission doc → engine
 * /v1/invite/{token}/submit. Public by design — the rlc_ token pins
 * the assessment; the engine rejects any body whose assessment_id or
 * tenant_id disagrees with it. Returns acceptance + chain attestation,
 * never the score report.
 */
export async function POST(
  req: Request,
  { params }: { params: Promise<{ token: string }> },
) {
  const { token } = await params;
  const body = await req.text();
  const res = await fetch(`${API}/v1/invite/${token}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
