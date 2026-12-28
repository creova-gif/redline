import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * DELETE proxy: revoke a candidate invite → engine
 * /v1/assessments/{id}/invite/{tid}.
 */
export async function DELETE(
  _req: Request,
  { params }: { params: Promise<{ id: string; tid: string }> },
) {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const { id, tid } = await params;
  const res = await fetch(`${API}/v1/assessments/${id}/invite/${tid}`, {
    method: "DELETE",
    headers: { "X-Api-Key": API_KEY },
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
