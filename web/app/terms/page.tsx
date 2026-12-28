import { MktFooter, MktNav } from "@/components/Marketing";

export const metadata = {
  title: "Terms — Redline",
};

export default function Terms() {
  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>Plain terms for a pilot product.</h1>
          <p className="lede">
            These terms govern use of the hosted Redline service during
            the pilot period. The engine's open-source license covers
            self-hosted use.
          </p>
        </section>

        <section className="mkt-band">
          <div className="mkt-grid">
            <div className="mkt-card">
              <h3>The service</h3>
              <p>
                Redline scores work-sample submissions against versioned
                rubrics and produces tamper-evident audit records.
                Scores are decision-support signals, not hiring
                decisions; final judgment stays with the employer.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Acceptable use</h3>
              <p>
                Don't probe other tenants, replay or forge invite/share
                tokens, or attempt to extract planted flaws or
                ground-truth content from redacted surfaces.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Result tags</h3>
              <p>
                Scores carry a data-maturity tag (synthetic, laboratory,
                pilot, production). Pilot-tagged results must not be
                represented as production-calibrated.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Candidate rights</h3>
              <p>
                Candidates owe no fee and need no account. Employers
                must not use assessment records to discriminate on
                protected grounds.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Availability</h3>
              <p>
                Pilot-period service is provided as-is with no SLA.
                The audit chain and export mean your records survive
                our downtime — verify them yourself.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Contact</h3>
              <p>
                Questions about these terms:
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
