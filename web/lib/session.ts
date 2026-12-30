import { cookies } from "next/headers";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

export const SESSION_COOKIE = "rl_session";

export type Actor =
  | { kind: "recruiter"; actor: string; username: string }
  | { kind: "invalid" }
  | { kind: "none" };

/**
 * Resolve the rl_session cookie to an audit actor. The engine is the
 * authority — a revoked or expired rls_ bearer fails closed so writes
 * 401 and force re-login. No cookie means the shared-passphrase path;
 * writes carry the generic web actor.
 */
export async function sessionActor(): Promise<Actor> {
  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  if (!token) return { kind: "none" };
  let res: Response;
  try {
    res = await fetch(`${API}/v1/auth/session`, {
      cache: "no-store",
      headers: { "X-Session": token },
    });
  } catch {
    return { kind: "none" };
  }
  if (!res.ok) return { kind: "invalid" };
  const data = await res.json();
  return {
    kind: "recruiter",
    actor: `recruiter:${data.user.username}`,
    username: data.user.username,
  };
}

/** Actor header value for engine writes, plus a 401 body when the
 * presented session is dead. */
export async function writeActor(): Promise<{
  actor: string;
  expired: boolean;
}> {
  const s = await sessionActor();
  if (s.kind === "invalid") return { actor: "", expired: true };
  return {
    actor: s.kind === "recruiter" ? s.actor : "web:employer",
    expired: false,
  };
}
