import Link from "next/link";
import {
  MktFooter,
  MktNav,
  MarginNote,
  Strike,
} from "@/components/Marketing";

export default function Landing() {
  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>
            The <Strike>résumé</Strike> says who.
            <br />
            The <em>edit</em> shows how.
          </h1>
          <p className="lede">
            Redline hands candidates a deliberately flawed proposal and
            scores what they <strong>question, fix, and delegate to
            AI</strong> — not the document they produce. Every mark is
            chained into a tamper-evident audit trail, and every
            candidate keeps proof of the work.
          </p>
          <div className="actions">
            <Link href="/demo" className="mkt-btn solid">
              Mark a flawed proposal
            </Link>
            <Link href="/product" className="mkt-btn">
              How it works
            </Link>
          </div>
        </section>

        <section className="mkt-band">
          <h2>
            Score the <em>judgment</em>, not the deliverable.
          </h2>
          <div className="mkt-grid">
            <div className="mkt-card">
              <span className="num">01</span>
              <h3>Assign</h3>
              <p>
                Pick a flawed proposal from the shared library. Mint an
                invite — one link, one assessment, revocable.
              </p>
            </div>
            <div className="mkt-card">
              <span className="num">02</span>
              <h3>Candidate marks</h3>
              <p>
                They comment, propose fixes, and declare their AI use —
                hashed into the record, never stored raw.
              </p>
            </div>
            <div className="mkt-card">
              <span className="num">03</span>
              <h3>Rubric scores</h3>
              <p>
                Questioned, fixed, directed-AI — three dimensions of
                judgment a polished PDF can't fake.
              </p>
            </div>
            <div className="mkt-card">
              <span className="num">04</span>
              <h3>Sealed proof</h3>
              <p>
                A hash-chained audit trail and a shareable proof page
                the candidate owns. <MarginNote>not a badge</MarginNote>
              </p>
            </div>
          </div>
        </section>

        <section className="mkt-band night">
          <h2>Measured, not banned.</h2>
          <p>
            Candidates use AI — pretending otherwise is how you get
            silent polish. Redline asks them to declare it, hashes the
            prompts, and scores direction quality. The cleanest edit is
            the red flag; the honest delegation is the signal.
          </p>
          <div className="tag-row">
            <span className="rtag strong">strong</span>
            <span className="rtag review">review</span>
            <span className="rtag">open</span>
            <span className="rtag polish">silent-polish</span>
          </div>
        </section>

        <section className="mkt-band">
          <h2>A marked doc, on the record.</h2>
          <div className="mkt-doc">
            <p>
              "We recommend a <mark>full rewrite in Rust</mark> to
              improve reliability."
              <MarginNote> for what, exactly?</MarginNote>
            </p>
            <p>
              "The rollout can finish <mark>in one sprint</mark>."
              <MarginNote> says who?</MarginNote>
            </p>
            <p>
              "No security review is needed since we use
              <mark>standard libraries</mark>."
              <MarginNote> this is the flaw</MarginNote>
            </p>
          </div>
          <p className="mkt-label" style={{ marginTop: "1rem" }}>
            specimen — planted flaws live server-side, never on this page
          </p>
          <p style={{ marginTop: "1rem" }}>
            Every underline is a candidate's mark. Every margin note is
            their judgment, on the record.
          </p>
          <div className="actions" style={{ marginTop: "1.5rem" }}>
            <Link href="/candidates" className="mkt-btn">
              What candidates get
            </Link>
            <Link href="/security" className="mkt-btn">
              Security &amp; method
            </Link>
          </div>
        </section>
      </main>
      <MktFooter />
    </div>
  );
}
