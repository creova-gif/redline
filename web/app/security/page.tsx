import Link from "next/link";
import { MktFooter, MktNav, MarginNote } from "@/components/Marketing";

export const metadata = {
  title: "Security & method — Redline",
};

export default function Security() {
  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>
            Built so a leak proves <em>nothing</em>.
          </h1>
          <p className="lede">
            Trust is a digest, not a badge. Redline's integrity claims
            are mechanisms you can re-check — not certifications we
            assert.
          </p>
        </section>

        <section className="mkt-band">
          <div className="mkt-grid">
            <div className="mkt-card">
              <h3>Chained at write time</h3>
              <p>
                Every state transition — assign, submit, score, mint —
                is hash-chained before the write lands. Rewriting
                history breaks the chain loudly.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Hashes, not payloads</h3>
              <p>
                API keys, invite tokens, and AI prompt telemetry persist
                as SHA-256 only. A leaked table yields no credentials
                and no candidate text.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Redaction by construction</h3>
              <p>
                Candidate docs are built without flaws, ground truth, or
                tenant internals — there's no filter to bypass because
                the data was never in the doc.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Smallest credential</h3>
              <p>
                Tenant keys scope one tenant; platform keys only
                administer the library; invites pin one assessment;
                share tokens pin one report.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Verify it yourself</h3>
              <p>
                <code>GET /v1/audit</code> returns your events with
                digests — recompute them client-side.
                <MarginNote>don't trust us</MarginNote>
              </p>
            </div>
            <div className="mkt-card">
              <h3>Portable on exit</h3>
              <p>
                Canonical-JSON tenant export with per-record checksums.
                Your data leaves with you, verifiably intact.
              </p>
            </div>
          </div>
        </section>

        <section className="mkt-band night">
          <h2>Scores are calibrated, not vibes.</h2>
          <p>
            Rubrics are versioned. Result tags —
            synthetic / laboratory / pilot / production — state what the
            data actually is, and outcome calibration correlates scores
            with downstream decisions only for tenants who record them.
            Held-out evaluations check the rubric against labels the
            scorer never saw.
          </p>
        </section>

        <section className="mkt-band">
          <h2>Compliance posture, stated honestly.</h2>
          <div className="mkt-grid">
            <div className="mkt-card">
              <h3>SOC 2</h3>
              <p>
                In audit preparation — not claimed. The threat model is
                public in the repository (<code>docs/THREAT_MODEL.md</code>).
              </p>
            </div>
            <div className="mkt-card">
              <h3>Data minimization</h3>
              <p>
                Candidate identity is an opaque id; AI payloads are
                hashes; candidates need no account.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Responsible disclosure</h3>
              <p>
                Found something? <a href="mailto:hello@redline.work">hello@redline.work</a> — we fix loudly.
              </p>
            </div>
          </div>
          <div className="actions" style={{ marginTop: "2rem" }}>
            <Link href="/pricing" className="mkt-btn solid">
              Start a pilot
            </Link>
          </div>
        </section>
      </main>
      <MktFooter />
    </div>
  );
}
