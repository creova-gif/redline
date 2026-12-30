import { NextResponse } from "next/server";
import { writeActor } from "../../../lib/session";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * candidates proxy — tenant org data. The API key is held server-side; the
 * engine scopes rows to the key's tenant.
 */
export async function GET() {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const res = await fetch(`${API}/v1/candidates`, {
    cache: "no-store",
    headers: { "X-Api-Key": API_KEY },
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}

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
  const res = await fetch(`${API}/v1/candidates`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
      "X-Actor": actor,
    },
    body,
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
