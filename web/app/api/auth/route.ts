import { NextRequest, NextResponse } from "next/server";
import { createHash } from "crypto";

/**
 * POST /api/auth { passphrase, next } — exchange the shared dashboard
 * passphrase for an 8h HttpOnly cookie. Unset REDLINE_DASHBOARD_TOKEN
 * denies every login (deny-by-default).
 */

const TTL_S = 8 * 3600;

export async function POST(req: NextRequest) {
  const secret = process.env.REDLINE_DASHBOARD_TOKEN;
  if (!secret) {
    return NextResponse.json(
      { error: "no dashboard token configured (set REDLINE_DASHBOARD_TOKEN)" },
      { status: 503 }
    );
  }
  let body: { passphrase?: string; next?: string };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "invalid JSON" }, { status: 400 });
  }
  if (body.passphrase !== secret) {
    return NextResponse.json({ error: "wrong passphrase" }, { status: 401 });
  }
  const exp = Math.floor(Date.now() / 1000) + TTL_S;
  const hex = createHash("sha256")
    .update(`${secret}|${exp}`)
    .digest("hex");
  const next =
    body.next && body.next.startsWith("/") && !body.next.startsWith("//")
      ? body.next
      : "/pipeline";
  const res = NextResponse.json({ ok: true, next });
  res.cookies.set("rl_dash", `${exp}:${hex}`, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    maxAge: TTL_S,
    path: "/",
  });
  return res;
}
