import { NextResponse } from "next/server";
import { writeActor } from "../../../lib/session";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * Tenant-scoped outcome routes. GET lists recorded decisions so the
 * pipeline can show them; POST records one — the license
 * (ATS_CALIBRATION feature) and wall-clock `at` are injected
 * server-side so neither ships to the client.
 */
export async function GET() {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const res = await fetch(`${API}/v1/outcomes`, {
    headers: { "X-Api-Key": API_KEY },
    cache: "no-store",
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}

export async function POST(req: Request) {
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
  const body = (await req.json()) as {
    assessment_id?: string;
    decision?: string;
  };
  if (!body.assessment_id || !body.decision) {
    return NextResponse.json(
      { error: "missing assessment_id or decision" },
      { status: 400 },
    );
  }
    const { actor, expired } = await writeActor();
  if (expired) {
    return NextResponse.json(
      { error: "session expired — sign in again" },
      { status: 401 },
    );
  }
  const res = await fetch(`${API}/v1/outcomes`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
      "X-Actor": actor,
    },
    body: JSON.stringify({
      assessment_id: body.assessment_id,
      decision: body.decision,
      at: new Date().toISOString(),
      license,
    }),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
