import Link from "next/link";
import { MktFooter, MktNav } from "@/components/Marketing";

export const metadata = {
  title: "Pricing — Redline",
};

export default function Pricing() {
  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>
            Pay for <em>signal</em>, not seats.
          </h1>
          <p className="lede">
            One flat tier per stage of adoption. No per-candidate
            metering — invites are meant to be sent.
          </p>
        </section>

        <div className="mkt-tiers">
          <div className="mkt-tier">
            <h3>Evaluate</h3>
            <div className="price">
              $0 <span>/ forever</span>
            </div>
            <ul>
              <li>Open-source engine + demo corpus</li>
              <li>Self-hosted, single tenant</li>
              <li>Synthetic-tagged scoring</li>
              <li>Audit chain + export</li>
            </ul>
            <Link href="/demo" className="mkt-btn">
              Run it yourself
            </Link>
          </div>
          <div className="mkt-tier featured">
            <h3>Pilot</h3>
            <div className="price">
              $400 <span>/ month</span>
            </div>
            <ul>
              <li>Hosted tenant + API keys</li>
              <li>Candidate invite links + deadlines</li>
              <li>Proof-of-work share pages</li>
              <li>Partner-verifiable audit endpoint</li>
              <li>Pilot-tagged evaluation data</li>
            </ul>
            <a href="mailto:hello@redline.work" className="mkt-btn solid">
              Start a pilot
            </a>
          </div>
          <div className="mkt-tier">
            <h3>Enterprise</h3>
            <div className="price">
              $2,200 <span>/ month</span>
            </div>
            <ul>
              <li>Everything in Pilot</li>
              <li>Domain-specific flaw packs</li>
              <li>Outcome calibration (ATS)</li>
              <li>Custom rubric versions</li>
              <li>Dedicated deployment options</li>
            </ul>
            <a href="mailto:hello@redline.work" className="mkt-btn">
              Talk to us
            </a>
          </div>
        </div>

        <section className="mkt-band">
          <h2>Side by side.</h2>
          <table className="mkt-table">
            <thead>
              <tr>
                <th>capability</th>
                <th>evaluate</th>
                <th>pilot</th>
                <th>enterprise</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Engine + rubric</td>
                <td>✓</td>
                <td>✓</td>
                <td>✓</td>
              </tr>
              <tr>
                <td>Candidate invites</td>
                <td>self-hosted</td>
                <td>✓</td>
                <td>✓</td>
              </tr>
              <tr>
                <td>Proof pages</td>
                <td>—</td>
                <td>✓</td>
                <td>✓</td>
              </tr>
              <tr>
                <td>Outcome calibration</td>
                <td>—</td>
                <td>—</td>
                <td>✓</td>
              </tr>
              <tr>
                <td>Custom flaw packs</td>
                <td>—</td>
                <td>—</td>
                <td>✓</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section className="mkt-band">
          <h2>Asked already.</h2>
          <div className="mkt-grid">
            <div className="mkt-card">
              <h3>Do candidates pay anything?</h3>
              <p>
                Never. Invites are free for the person doing the work —
                and their proof page stays theirs even if you churn.
              </p>
            </div>
            <div className="mkt-card">
              <h3>What counts as an assessment?</h3>
              <p>
                One flawed proposal assigned to one candidate. Invites
                and re-sends don't meter; submissions score once.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Can we self-host forever?</h3>
              <p>
                Yes — the engine is open. The hosted tiers buy
                provisioning, proof pages, and the calibration moat.
              </p>
            </div>
          </div>
        </section>
      </main>
      <MktFooter />
    </div>
  );
}
