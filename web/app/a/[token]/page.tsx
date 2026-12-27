import type { CandidateInvite } from "@/lib/schema";
import InviteEditor from "./InviteEditor";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

/**
 * Candidate invite landing (ADR-012). Fetches the redacted doc
 * server-side; the rlc_ token in the URL is the entire credential —
 * no API key anywhere on this path.
 */
export default async function InvitePage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const res = await fetch(`${API}/v1/invite/${token}`, { cache: "no-store" });
  if (!res.ok) {
    return (
      <main>
        <h1>REDLINE</h1>
        <p className="meta">
          This invite link is invalid, expired, or has been revoked.
        </p>
      </main>
    );
  }
  const invite = (await res.json()) as CandidateInvite;
  return (
    <main>
      <h1>{invite.proposal.title}</h1>
      <p className="meta">
        Review the proposal below. Select text to comment or propose a
        fix. What you question, fix, and delegate is what gets scored.
        {invite.due_at ? ` Due ${invite.due_at}.` : ""}
      </p>
      <InviteEditor token={token} invite={invite} />
    </main>
  );
}
