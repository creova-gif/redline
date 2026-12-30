import { NextResponse } from "next/server";
import { writeActor } from "../../../lib/session";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * POST proxy: {report_id} → engine /v1/reports/{id}/share.
 * Injects the deployment's license token server-side so it never ships
 * to the client. The candidate-facing editor only ever sees the
 * resulting share path.
 */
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
  const body = (await req.json()) as { report_id?: string };
  if (!body.report_id) {
    return NextResponse.json({ error: "missing report_id" }, { status: 400 });
  }
  const { actor, expired } = await writeActor();
  if (expired) {
    return NextResponse.json(
      { error: "session expired — sign in again" },
      { status: 401 },
    );
  }
  const res = await fetch(`${API}/v1/reports/${body.report_id}/share`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
      "X-Actor": actor,
    },
    body: JSON.stringify({ license }),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
