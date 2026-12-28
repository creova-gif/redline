import Link from "next/link";
import { MktFooter, MktNav, MarginNote } from "@/components/Marketing";

export const metadata = {
  title: "For candidates — Redline",
};

export default function Candidates() {
  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>
            Didn't get the job?
            <br />
            Still get <em>this</em>.
          </h1>
          <p className="lede">
            A Redline assessment produces something you keep: a
            shareable, tamper-evident proof page of the judgment you
            showed — not a black-box rejection.
          </p>
        </section>

        <section className="mkt-band">
          <h2>Review a flawed proposal. That's it.</h2>
          <p>
            No leetcode, no take-home that vanishes into a void. You get
            a link, you read a deliberately flawed proposal, and you mark
            it up — what you'd question, what you'd fix, where you'd
            delegate to AI. Your marks are the score.
          </p>
          <div className="mkt-grid">
            <div className="mkt-card">
              <h3>One link, no account</h3>
              <p>
                Your invite link is the whole credential. Open it, mark
                the doc, submit before the deadline. Nothing to install,
                nothing to sign up for.
              </p>
            </div>
            <div className="mkt-card">
              <h3>AI is measured, not banned</h3>
              <p>
                Declare your prompts and pastes — they're hashed, never
                stored raw. Good direction is scored as a skill, not
                treated as cheating.
              </p>
            </div>
            <div className="mkt-card">
              <h3>A sealed attestation</h3>
              <p>
                On submit you get a chain attestation — a digest proving
                exactly what you handed in, before anyone scores it.
              </p>
            </div>
            <div className="mkt-card">
              <h3>Proof you can share</h3>
              <p>
                Employers can mint you a public proof page — dimension
                scores plus the audit attestation, redacted of
                internals. <MarginNote>it travels with you</MarginNote>
              </p>
            </div>
          </div>
        </section>

        <section className="mkt-band night">
          <h2>You can't be scored on secrets.</h2>
          <p>
            The doc you see is redacted by construction: the planted
            flaws, ground-truth fixes, and employer internals never leave
            the server — so the game can't be spoiled by leaks, and you
            can't be graded on information you never had. Scores stay
            the employer's artifact; the proof page is yours.
          </p>
        </section>

        <section className="mkt-band">
          <div className="actions">
            <Link href="/demo" className="mkt-btn solid">
              Feel the marking flow
            </Link>
            <Link href="/security" className="mkt-btn">
              How your data is handled
            </Link>
          </div>
        </section>
      </main>
      <MktFooter />
    </div>
  );
}
