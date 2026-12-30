import { NextResponse } from "next/server";
import { writeActor } from "../../../../lib/session";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const API_KEY = process.env.REDLINE_API_KEY;

/**
 * DELETE proxy: disable a recruiter account → engine
 * /v1/users/{username}. Disable is soft — sessions for the account
 * stop resolving immediately.
 */
export async function DELETE(
  _req: Request,
  { params }: { params: Promise<{ username: string }> },
) {
  if (!API_KEY) {
    return NextResponse.json(
      { error: "no API key configured (set REDLINE_API_KEY)" },
      { status: 403 },
    );
  }
  const { actor, expired } = await writeActor();
  if (expired) {
    return NextResponse.json(
      { error: "session expired — sign in again" },
      { status: 401 },
    );
  }
  const { username } = await params;
  const res = await fetch(`${API}/v1/users/${username}`, {
    method: "DELETE",
    headers: { "X-Api-Key": API_KEY, "X-Actor": actor },
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
