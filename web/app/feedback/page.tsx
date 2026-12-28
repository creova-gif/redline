"use client";

import { useState } from "react";
import { MktFooter, MktNav } from "@/components/Marketing";

export default function Feedback() {
  const [body, setBody] = useState("");
  const [source, setSource] = useState("employer");
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const res = await fetch("/api/feedback", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ source, body }),
    });
    const data = await res.json();
    setBusy(false);
    if (!res.ok) {
      setError(data.error ?? `error ${res.status}`);
      return;
    }
    setDone(data.id);
  }

  return (
    <div className="mkt">
      <MktNav />
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>
            Tell us what <em>broke</em> —<br />
            or what worked.
          </h1>
          <p className="lede">
            Pilot feedback lands in a tamper-evident intake — receipt is
            chained into the audit log before anyone reads it. No
            account needed.
          </p>
          {done ? (
            <p className="mkt-label" role="status">
              received — <code>{done}</code>. Thank you.
            </p>
          ) : (
            <form
              onSubmit={submit}
              className="mkt-login"
              style={{ maxWidth: "40rem", flexDirection: "column" }}
            >
              <label htmlFor="source">you are</label>
              <select
                id="source"
                value={source}
                onChange={(e) => setSource(e.target.value)}
              >
                <option value="employer">an employer</option>
                <option value="candidate">a candidate</option>
                <option value="visitor">just looking</option>
              </select>
              <label htmlFor="body">what happened?</label>
              <textarea
                id="body"
                value={body}
                onChange={(e) => setBody(e.target.value)}
                rows={5}
                required
                style={{ flex: 1 }}
              />
              <button className="mkt-btn solid" disabled={busy}>
                {busy ? "sending…" : "Send it"}
              </button>
            </form>
          )}
          {error && (
            <p className="mkt-error" role="alert">
              {error}
            </p>
          )}
        </section>
      </main>
      <MktFooter />
    </div>
  );
}
