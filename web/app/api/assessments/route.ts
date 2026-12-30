import { NextResponse } from "next/server";
import { writeActor } from "../../../lib/session";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * GET proxy: list this deployment's assessments (pilot demo pick-up).
 * The API key is held server-side; the engine scopes the response to
 * the key's tenant — no other tenant's rows are reachable.
 */
export async function GET() {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const res = await fetch(`${API}/v1/assessments`, {
    cache: "no-store",
    headers: { "X-Api-Key": API_KEY },
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}

/**
 * POST proxy: assign a new assessment → engine /v1/assessments.
 * Body is the assignment doc (candidate_id, role_id, proposal_id,
 * assigned_at, due_at); tenant_id is injected server-side from the
 * deployment's key — the browser can't assert a tenant.
 */
export async function POST(req: Request) {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const body = await req.text();
    const { actor, expired } = await writeActor();
  if (expired) {
    return NextResponse.json(
      { error: "session expired — sign in again" },
      { status: 401 },
    );
  }
  const res = await fetch(`${API}/v1/assessments`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
      "X-Actor": actor,
    },
    body, // tenant_id omitted: the engine injects the key's tenant
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
