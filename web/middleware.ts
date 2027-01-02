import { NextRequest, NextResponse } from "next/server";

/**
 * Employer-surface gate. /pipeline and the tenant-data proxies render
 * through server-held credentials, so they need a boundary: a shared
 * dashboard passphrase (REDLINE_DASHBOARD_TOKEN) exchanged for an
 * expiring HttpOnly cookie at /login. Deny-by-default in production —
 * unset secret means login can never succeed.
 *
 * Open by design: /api/invite/* (rlc_ token is the credential) and
 * /api/submissions (demo path — candidates hold no dashboard cookie).
 */

const PROTECTED = [
  "/pipeline",
  "/reports",
  "/analytics",
  "/audit",
  "/settings",
  "/api/assessments",
  "/api/reports",
  "/api/proposals",
  "/api/roles",
  "/api/candidates",
  "/api/users",
  "/api/share",
  "/api/outcomes",
  "/api/audit",
  "/api/calibration",
];
const COOKIE = "rl_dash";

async function digest(text: string): Promise<string> {
  const buf = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(text)
  );
  return Array.from(new Uint8Array(buf))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export async function validCookie(
  secret: string,
  value: string | undefined
): Promise<boolean> {
  if (!value) return false;
  const [exp, hex] = value.split(":", 2);
  const expN = Number(exp);
  if (!exp || !hex || !Number.isFinite(expN) || expN * 1000 < Date.now()) {
    return false;
  }
  return (await digest(`${secret}|${exp}`)) === hex;
}

export async function middleware(req: NextRequest) {
  const secret = process.env.REDLINE_DASHBOARD_TOKEN;
  if (!secret && process.env.NODE_ENV !== "production") {
    return NextResponse.next();
  }
  const hit = PROTECTED.some((p) => req.nextUrl.pathname.startsWith(p));
  if (!hit) return NextResponse.next();
  if (
    secret &&
    (await validCookie(secret, req.cookies.get(COOKIE)?.value))
  ) {
    return NextResponse.next();
  }
  if (req.nextUrl.pathname.startsWith("/api/")) {
    return NextResponse.json({ error: "dashboard auth required" }, { status: 401 });
  }
  const login = req.nextUrl.clone();
  login.pathname = "/login";
  login.search = `?next=${encodeURIComponent(req.nextUrl.pathname)}`;
  return NextResponse.redirect(login);
}

export const config = {
  matcher: [
    "/pipeline/:path*",
    "/reports/:path*",
    "/analytics/:path*",
    "/audit/:path*",
    "/settings/:path*",
    "/api/assessments/:path*",
    "/api/reports/:path*",
    "/api/proposals/:path*",
    "/api/roles/:path*",
    "/api/candidates/:path*",
    "/api/users/:path*",
    "/api/share/:path*",
    "/api/outcomes/:path*",
    "/api/audit/:path*",
    "/api/calibration/:path*",
  ],
};
