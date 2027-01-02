import { NextResponse } from "next/server";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * GET proxy: engine /v1/calibration?tag=…&threshold=… — the
 * license-gated calibration report. The deployment's license rides
 * the X-License header server-side so it never ships to the client.
 */
export async function GET(req: Request) {
  const license = process.env.REDLINE_DEMO_LICENSE;
  if (!license) {
    return NextResponse.json(
      { error: "no license configured (set REDLINE_DEMO_LICENSE)" },
      { status: 403 },
    );
  }
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const qs = new URL(req.url).search;
  const res = await fetch(`${API}/v1/calibration${qs}`, {
    headers: { "X-Api-Key": API_KEY, "X-License": license },
    cache: "no-store",
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
