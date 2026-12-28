import Link from "next/link";
import { MktFooter, MktNav, MarginNote } from "@/components/Marketing";

export const metadata = {
  title: "Product — Redline",
};

export default function Product() {
  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>
            One flawed doc in. <em>Judgment</em> out.
          </h1>
          <p className="lede">
            Redline is the "edit a flawed proposal" work sample,
            productized: a scored, attested, portable record of how a
            candidate reviews real work.
          </p>
        </section>

        <section className="mkt-band">
          <h2>From assignment to sealed record.</h2>
          <div className="mkt-grid">
            <div className="mkt-card">
              <h3>Proposal library</h3>
              <p>
                A shared, domain-tagged library of deliberately flawed
                proposals — planted issues with ground-truth fixes and
                rubric anchors, versioned per release.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Invite tokens</h3>
              <p>
                One <code>rlc_</code> link pins one assessment. Revocable
                per invite, deadline-enforced, no account needed on the
                candidate side.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Ops capture</h3>
              <p>
                Comments, proposed edits, and declared AI telemetry land
                as a structured submission — the evaluable unit, not the
                edited text.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Rubric report</h3>
              <p>
                Questioned · fixed · directed-AI scores with evidence
                anchored to specific marks, tagged
                synthetic/pilot/production so data is never oversold.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Audit chain</h3>
              <p>
                Assign → submit → score → mint — every transition is
                hash-chained. Partners re-walk it themselves via
                <code> GET /v1/audit</code>. <MarginNote>verify, don't
                trust</MarginNote>
              </p>
            </div>
            <div className="mkt-card">
              <h3>Proof pages</h3>
              <p>
                The candidate keeps a public, redacted proof-of-work
                page — shareable evidence that travels with the person.
              </p>
            </div>
          </div>
        </section>

        <section className="mkt-band night">
          <h2>The artifact is the behavior.</h2>
          <p>
            A strong résumé is cheap to polish. A clean proposal is one
            prompt away. What resists cheap fabrication is the trail:
            which spans a candidate questioned, which fixes they chose,
            how they directed the model — anchored, timestamped, and
            hash-chained. That trail is the product.
          </p>
        </section>

        <section className="mkt-band">
          <div className="actions">
            <Link href="/demo" className="mkt-btn solid">
              Try it on the demo doc
            </Link>
            <Link href="/pricing" className="mkt-btn">
              Pricing
            </Link>
          </div>
        </section>
      </main>
      <MktFooter />
    </div>
  );
}
