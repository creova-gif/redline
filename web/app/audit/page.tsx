"use client";

import { useCallback, useEffect, useState } from "react";
import { OpsNav } from "@/components/OpsNav";
import type { AuditEvent, AuditVerify } from "@/lib/schema";

/**
 * Audit trail — chain explorer (kit screen 04d). The tenant's own
 * events verbatim with digests; the server re-verifies the full
 * chain and reports it. Night register — the ledger surface.
 */
const FILTERS: { id: string; label: string; match: (a: string) => boolean }[] = [
  { id: "all", label: "All", match: () => true },
  {
    id: "marks",
    label: "Marks",
    match: (a) =>
      a.startsWith("mark.") ||
      a.startsWith("submission.") ||
      a.startsWith("telemetry."),
  },
  {
    id: "ai",
    label: "AI",
    match: (a) => a.startsWith("ai.") || a.startsWith("telemetry."),
  },
  {
    id: "system",
    label: "System",
    match: (a) =>
      !a.startsWith("mark.") &&
      !a.startsWith("submission.") &&
      !a.startsWith("ai.") &&
      !a.startsWith("telemetry."),
  },
];

function eventColor(action: string): string {
  if (action.startsWith("ai.") || action.startsWith("telemetry."))
    return "var(--cobalt-night)";
  if (action.startsWith("mark.") || action.startsWith("submission."))
    return "var(--vermilion-night)";
  if (action.includes("scored") || action.includes("sealed"))
    return "var(--seal)";
  return "var(--night-dim)";
}

function payloadLine(p: Record<string, unknown>): string {
  return Object.entries(p)
    .map(([k, v]) => `${k} ${String(v)}`)
    .join(" · ");
}

export default function AuditPage() {
  const [doc, setDoc] = useState<AuditVerify | null>(null);
  const [filter, setFilter] = useState("all");
  const [err, setErr] = useState("");
  const [spin, setSpin] = useState(false);

  const load = useCallback(async () => {
    setSpin(true);
    try {
      const res = await fetch("/api/audit");
      const d = await res.json();
      if (!res.ok) {
        setErr(d.error ?? `audit error ${res.status}`);
        return;
      }
      setDoc(d as AuditVerify);
      setErr("");
    } catch {
      setErr("engine unreachable");
    } finally {
      setSpin(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const events: AuditEvent[] = [...(doc?.events ?? [])]
    .sort((a, b) => b.seq - a.seq)
    .filter((e) => FILTERS.find((f) => f.id === filter)?.match(e.action));

  return (
    <div className="app night">
      <OpsNav />
      <main className="app-main">
        <header className="app-head">
          <div>
            <span className="kicker">audit trail</span>
            <h1>
              Every mark, <em>chained.</em>
            </h1>
          </div>
          <div className="side">
            <span className="muted mono" style={{ fontSize: "0.72rem" }}>
              {doc ? `${doc.events.length} events · tenant slice` : ""}
            </span>
          </div>
        </header>
        {err && (
          <p className="err" role="alert">
            error: {err}
          </p>
        )}

        <div className="pills" style={{ marginBottom: "1.5rem" }}>
          {FILTERS.map((f) => (
            <button
              key={f.id}
              className={`pill ${filter === f.id ? "on" : ""}`}
              onClick={() => setFilter(f.id)}
            >
              {f.label}
            </button>
          ))}
        </div>

        <div className="two-col">
          <section className="card" style={{ padding: 0, background: "var(--night-2)", borderColor: "var(--night-line)" }}>
            <table className="tbl">
              <thead>
                <tr>
                  <th>seq</th>
                  <th>event</th>
                  <th>payload</th>
                  <th>digest</th>
                  <th>actor</th>
                </tr>
              </thead>
              <tbody>
                {events.map((e) => (
                  <tr key={e.seq}>
                    <td className="dim mono">{String(e.seq).padStart(2, "0")}</td>
                    <td className="mono" style={{ color: eventColor(e.action), fontSize: "0.78rem" }}>
                      {e.action}
                    </td>
                    <td className="dim" style={{ maxWidth: "26rem" }}>
                      {payloadLine(e.payload)}
                    </td>
                    <td className="mono dim" style={{ fontSize: "0.72rem" }}>
                      {e.digest.slice(0, 10)}…{e.digest.slice(-4)}
                    </td>
                    <td className="dim mono" style={{ fontSize: "0.68rem" }}>
                      {e.actor.split("/").pop()}
                    </td>
                  </tr>
                ))}
                {events.length === 0 && (
                  <tr>
                    <td colSpan={5} className="dim">
                      {doc ? "no events in this slice" : "loading…"}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>

          <div className="rail">
            <section className="card" style={{ background: "var(--night-2)", borderColor: "var(--night-line)" }}>
              <div className="card-label">chain head</div>
              <div
                style={{
                  fontFamily: "var(--display)",
                  fontSize: "2.2rem",
                  color: "var(--night-text)",
                }}
              >
                seq {doc?.head?.seq ?? "—"}
              </div>
              <div className="mono dim" style={{ fontSize: "0.72rem", marginBottom: "1rem" }}>
                head digest {doc?.head?.digest.slice(0, 10)}…
              </div>
              {doc && (
                <p style={{ fontSize: "0.82rem", color: doc.verified ? "var(--seal)" : "var(--vermilion-night)", margin: "0 0 0.8rem" }}>
                  {doc.verified ? "●" : "○"} {doc.verified ? "Verified" : "Broken"} ·
                  recomputed {doc.chain_length}/{doc.chain_length} links
                </p>
              )}
              <p className="muted" style={{ fontSize: "0.76rem", lineHeight: 1.6 }}>
                Every digest re-hashes to the next event. A tampered row
                breaks the chain downstream — loudly, not silently.
              </p>
              <button
                className="abtn primary"
                style={{ width: "100%", marginTop: "1rem" }}
                onClick={load}
                disabled={spin}
              >
                {spin ? "Re-verifying…" : "Re-verify chain"}
              </button>
            </section>

            <section className="card" style={{ background: "var(--night-2)", borderColor: "var(--night-line)" }}>
              <div className="card-label">what gets chained</div>
              <div className="row">
                <span style={{ color: "var(--vermilion-night)" }}>marks</span>
                <span className="v dim">every select, strike, question</span>
              </div>
              <div className="row">
                <span style={{ color: "var(--cobalt-night)" }}>ai prompts</span>
                <span className="v dim">hashed, never raw</span>
              </div>
              <div className="row">
                <span style={{ color: "var(--seal)" }}>seals &amp; scores</span>
                <span className="v dim">terminal events</span>
              </div>
              <div className="row">
                <span>outcomes</span>
                <span className="v dim">hire decisions, latest-wins</span>
              </div>
            </section>

            <p className="hand-note" style={{ fontSize: "1.05rem" }}>
              tamper = broken chain = loud failure
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
