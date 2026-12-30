import { NextRequest, NextResponse } from "next/server";
import { createHash } from "crypto";
import { SESSION_COOKIE, sessionActor } from "../../../lib/session";

/**
 * POST /api/auth — two login modes:
 *   { username, password, next } — per-recruiter account; the engine
 *     mints an rls_ session (12h) which rides in an HttpOnly cookie so
 *     proxies can attach X-Actor for per-person audit attribution.
 *   { passphrase, next } — shared ops passphrase (pre-IAM installs and
 *     emergency access); writes audit as the generic web actor.
 * Both modes also set the rl_dash gate cookie when
 * REDLINE_DASHBOARD_TOKEN is configured. Unset = login can never
 * succeed in production (deny-by-default).
 *
 * DELETE /api/auth — revoke the session server-side and clear both
 * cookies.
 */

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";
const TTL_S = 12 * 3600;

const COOKIE_OPTS = {
  httpOnly: true,
  sameSite: "lax" as const,
  secure: process.env.NODE_ENV === "production",
  maxAge: TTL_S,
  path: "/",
};

function gateCookie(secret: string): string {
  const exp = Math.floor(Date.now() / 1000) + TTL_S;
  const hex = createHash("sha256")
    .update(`${secret}|${exp}`)
    .digest("hex");
  return `${exp}:${hex}`;
}

function safeNext(next: unknown): string {
  return typeof next === "string" &&
    next.startsWith("/") &&
    !next.startsWith("//")
    ? next
    : "/pipeline";
}

export async function POST(req: NextRequest) {
  const secret = process.env.REDLINE_DASHBOARD_TOKEN;
  if (!secret) {
    return NextResponse.json(
      { error: "no dashboard token configured (set REDLINE_DASHBOARD_TOKEN)" },
      { status: 503 }
    );
  }
  let body: {
    username?: string;
    password?: string;
    passphrase?: string;
    next?: string;
  };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "invalid JSON" }, { status: 400 });
  }

  let sessionToken: string | null = null;
  let user: unknown = undefined;
  if (body.username !== undefined || body.password !== undefined) {
    // per-recruiter login — the engine verifies PBKDF2 and mints rls_
    const up = await fetch(`${API}/v1/auth/login`, {
      method: "POST",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: body.username ?? "",
        password: body.password ?? "",
      }),
    }).catch(() => null);
    if (!up) {
      return NextResponse.json(
        { error: "engine unreachable" },
        { status: 502 }
      );
    }
    const data = await up.json();
    if (!up.ok) {
      return NextResponse.json(
        { error: data.error ?? "login failed" },
        { status: up.status }
      );
    }
    sessionToken = data.token;
    user = data.user;
  } else if (body.passphrase !== secret) {
    return NextResponse.json({ error: "wrong passphrase" }, { status: 401 });
  }

  const res = NextResponse.json({
    ok: true,
    next: safeNext(body.next),
    ...(user !== undefined ? { user } : {}),
  });
  res.cookies.set("rl_dash", gateCookie(secret), COOKIE_OPTS);
  if (sessionToken) {
    res.cookies.set(SESSION_COOKIE, sessionToken, COOKIE_OPTS);
  }
  return res;
}

/**
 * GET /api/auth — who is signed in. Powers the pipeline's "signed in
 * as" line; returns 200 in every case so callers can branch on mode.
 */
export async function GET() {
  const s = await sessionActor();
  if (s.kind === "recruiter") {
    return NextResponse.json({ mode: "recruiter", username: s.username });
  }
  return NextResponse.json({
    mode: s.kind === "invalid" ? "expired" : "passphrase",
  });
}

export async function DELETE(req: NextRequest) {
  const token = req.cookies.get(SESSION_COOKIE)?.value;
  if (token) {
    try {
      await fetch(`${API}/v1/auth/logout`, {
        method: "POST",
        cache: "no-store",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
    } catch {
      // engine unreachable — cookies still clear; the rls_ bearer is
      // dead anyway once it expires
    }
  }
  const res = NextResponse.json({ ok: true });
  for (const name of [SESSION_COOKIE, "rl_dash"]) {
    res.cookies.set(name, "", { maxAge: 0, path: "/" });
  }
  return res;
}
