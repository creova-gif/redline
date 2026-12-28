import { MktFooter, MktNav } from "@/components/Marketing";

export const metadata = {
  title: "Privacy — Redline",
};

export default function Privacy() {
  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>What we keep, and what we can't.</h1>
          <p className="lede">
            Last updated: pilot period. This page describes what the
            service actually stores — it mirrors the implementation, not
            a template.
          </p>
        </section>

        <section className="mkt-band">
          <div className="mkt-grid">
            <div className="mkt-card">
              <h3>Candidates</h3>
              <p>
                Your identity is an opaque id chosen by the employer.
                Your marks and comments are stored as your submission.
                AI prompts you declare are persisted as SHA-256 hashes
                only — the raw text never reaches our store.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Employers</h3>
              <p>
                Assessments, submissions, and score reports are scoped
                to your tenant and reachable only with your API key.
                Keys are stored hashed; a database leak yields no
                usable credential.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Audit log</h3>
              <p>
                A shared, hash-chained event log records state
                transitions (assign, submit, score, mint). It contains
                ids and timestamps — not document bodies or prompts.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Proof pages</h3>
              <p>
                Public share tokens expose a redacted view: dimension
                scores plus the audit attestation. No flaws, no
                internals, no other candidates.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Your data leaves with you</h3>
              <p>
                Tenants can export everything as canonical JSON with
                per-record checksums. No format lock-in, no hostage
                data.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Questions</h3>
              <p>
                Privacy or deletion requests:
                <a href="mailto:hello@redline.work"> hello@redline.work</a>.
              </p>
            </div>
          </div>
        </section>
      </main>
      <MktFooter />
    </div>
  );
}
