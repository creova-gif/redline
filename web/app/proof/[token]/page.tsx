import Link from "next/link";

const API = process.env.REDLINE_API_URL ?? "http://localhost:8321";

type ProofDoc = {
  type: "ProofOfWork";
  report_id: string;
  rubric_version: string;
  result_tag: string;
  issued_at: string;
  scores: { dimension: string; score: number }[];
  attestation: { action: string; seq: number; digest: string } | null;
};

/**
 * Public proof-of-work page (wedge #35: managers recruit in public).
 * Server-rendered from the engine's /v1/share/{token}; the share token
 * is an HMAC credential bound to one report — no login, no tenant data.
 */
export default async function ProofPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const res = await fetch(`${API}/v1/share/${encodeURIComponent(token)}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    return (
      <main>
        <h1>Proof of work</h1>
        <p className="flaw-hint">
          {err.error ?? `unavailable (${res.status})`}
        </p>
        <Link href="/">← back to editor</Link>
      </main>
    );
  }
  const doc = (await res.json()) as ProofDoc;
  return (
    <main>
      <h1>Proof of work</h1>
      <p className="flaw-hint">
        work-sample evaluation · verified by redline · issued {doc.issued_at}
      </p>
      <table className="scores">
        <thead>
          <tr>
            <th>dimension</th>
            <th>score</th>
          </tr>
        </thead>
        <tbody>
          {doc.scores.map((s) => (
            <tr key={s.dimension}>
              <td>{s.dimension}</td>
              <td>{s.score.toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {doc.attestation && (
        <p className="flaw-hint">
          chain attestation — {doc.attestation.action} @ seq{" "}
          {doc.attestation.seq} · {doc.attestation.digest.slice(0, 24)}…
        </p>
      )}
      <p className="flaw-hint">
        report {doc.report_id} · rubric {doc.rubric_version} ·{" "}
        {doc.result_tag} data
      </p>
      <Link href="/">← back to editor</Link>
    </main>
  );
}
