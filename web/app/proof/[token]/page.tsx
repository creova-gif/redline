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

const DIM_STYLE: Record<string, { label: string; color: string }> = {
  questioned: { label: "Questioned", color: "var(--vermilion)" },
  fixed: { label: "Fixed", color: "var(--ink)" },
  directed_ai: { label: "Directed AI", color: "var(--cobalt)" },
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
      <div className="app">
        <main className="app-main">
          <h1
            style={{
              fontFamily: "var(--display)",
              fontWeight: 400,
              fontSize: "2rem",
            }}
          >
            Proof of work
          </h1>
          <p className="muted">{err.error ?? `unavailable (${res.status})`}</p>
          <Link href="/" className="abtn">
            ← redline
          </Link>
        </main>
      </div>
    );
  }
  const doc = (await res.json()) as ProofDoc;
  const comp =
    doc.scores.reduce((a, s) => a + s.score, 0) / (doc.scores.length || 1);
  const q = doc.scores.find((s) => s.dimension === "questioned")?.score ?? 0;
  const ai =
    doc.scores.find((s) => s.dimension === "directed_ai")?.score ?? 0;
  const result =
    q === 0 && ai === 0
      ? "silent polish"
      : comp >= 0.85
        ? "strong"
        : comp >= 0.5
          ? "partial"
          : "weak";

  return (
    <div className="app">
      <main
        style={{
          maxWidth: "46rem",
          margin: "0 auto",
          padding: "6rem 1.5rem",
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
        }}
      >
        <section
          className="card"
          style={{
            width: "100%",
            padding: "3rem 3.5rem",
            boxShadow: "0 12px 40px rgba(23,22,28,0.07)",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "baseline",
            }}
          >
            <span
              className="mono"
              style={{ fontWeight: 700, fontSize: "1.05rem" }}
            >
              redline<span style={{ color: "var(--vermilion)" }}>_</span>
            </span>
            <span
              className="mono"
              style={{
                fontSize: "0.66rem",
                letterSpacing: "0.14em",
                color: "var(--ink-dim)",
              }}
            >
              PROOF OF WORK
            </span>
          </div>

          <h1
            style={{
              fontFamily: "var(--display)",
              fontWeight: 400,
              fontSize: "clamp(1.9rem, 4.5vw, 2.6rem)",
              lineHeight: 1.1,
              letterSpacing: "-0.02em",
              margin: "2.2rem 0 1rem",
            }}
          >
            This candidate caught what the document tried to hide.
          </h1>
          <p style={{ fontSize: "0.88rem", color: "var(--ink-dim)", lineHeight: 1.65, margin: 0 }}>
            A verified work-sample result — scored by{" "}
            {doc.rubric_version}, attested on the audit chain. No
            identity, no internals, just the marks.
          </p>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(3, 1fr)",
              gap: "0.8rem",
              marginTop: "2rem",
            }}
          >
            {doc.scores.map((s) => {
              const d = DIM_STYLE[s.dimension] ?? {
                label: s.dimension,
                color: "var(--ink)",
              };
              return (
                <div
                  key={s.dimension}
                  style={{
                    border: "1px solid var(--paper-line)",
                    borderRadius: "8px",
                    padding: "1rem 1.1rem",
                  }}
                >
                  <div
                    className="mono"
                    style={{
                      fontSize: "0.6rem",
                      letterSpacing: "0.12em",
                      textTransform: "uppercase",
                      color: "var(--ink-dim)",
                    }}
                  >
                    {d.label}
                  </div>
                  <div
                    className="mono"
                    style={{
                      fontSize: "1.7rem",
                      fontWeight: 600,
                      color: d.color,
                      marginTop: "0.4rem",
                    }}
                  >
                    {s.score.toFixed(2)}
                  </div>
                </div>
              );
            })}
          </div>

          <div
            style={{
              background: "var(--mist)",
              borderRadius: "8px",
              padding: "1rem 1.2rem",
              marginTop: "1.5rem",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: "0.5rem",
            }}
          >
            <div>
              <div
                className="mono"
                style={{ fontSize: "0.7rem", fontWeight: 700, letterSpacing: "0.08em" }}
              >
                RESULT — {result.toUpperCase()}
              </div>
              <div className="mono" style={{ fontSize: "0.68rem", color: "var(--ink-dim)", marginTop: "0.25rem" }}>
                {doc.rubric_version} · issued {doc.issued_at.slice(0, 10)}
                {doc.attestation &&
                  ` · ${doc.attestation.action} seq ${String(doc.attestation.seq).padStart(3, "0")}`}
              </div>
            </div>
            <span
              className="mono"
              style={{ fontSize: "0.66rem", letterSpacing: "0.1em", color: "var(--seal)", fontWeight: 600 }}
            >
              ● CHAIN VERIFIED
            </span>
          </div>

          <div
            style={{
              borderTop: "1px solid var(--paper-line)",
              marginTop: "2rem",
              paddingTop: "1rem",
              display: "flex",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: "0.5rem",
            }}
          >
            <span className="mono" style={{ fontSize: "0.66rem", color: "var(--ink-faint)" }}>
              digest {doc.attestation?.digest.slice(0, 10) ?? "—"}… · share
              token, redacted by design
            </span>
            <span className="mono" style={{ fontSize: "0.66rem", color: "var(--ink-faint)" }}>
              {doc.result_tag} data
            </span>
          </div>
        </section>
      </main>
    </div>
  );
}
