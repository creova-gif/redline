import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

/**
 * GET proxy: candidate invite → engine /v1/invite/{token}.
 * Public by design — the rlc_ token in the URL is the entire
 * credential (bound to one assessment, revocable). No API key is
 * held or required on this path.
 */
export async function GET(
  _req: Request,
  { params }: { params: Promise<{ token: string }> },
) {
  const { token } = await params;
  try {
    const res = await fetch(`${API}/v1/invite/${token}`, {
      cache: "no-store",
    });
    const payload = await res.json();
    return NextResponse.json(payload, { status: res.status });
  } catch {
    return NextResponse.json(
      { error: "invite service unavailable" },
      { status: 502 },
    );
  }
}
