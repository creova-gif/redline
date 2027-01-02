"use client";

import { useEffect, useState } from "react";
import { OpsNav } from "@/components/OpsNav";
import { composite, verdict } from "@/lib/report";
import type {
  Assessment,
  CalibrationReport,
  Outcome,
  ScoreReport,
} from "@/lib/schema";

const BANDS = [
  { lo: 0.85, hi: 1.01, label: "0.85–1.00", tone: "var(--seal)" },
  { lo: 0.65, hi: 0.85, label: "0.65–0.84", tone: "var(--seal)" },
  { lo: 0.4, hi: 0.65, label: "0.40–0.64", tone: "var(--amber)" },
  { lo: 0, hi: 0.4, label: "<0.40", tone: "var(--vermilion)" },
];

/**
 * Analytics — cohort & calibration (kit screen 04b). Distribution,
 * silent-polish rate, and score→hire lift computed from the tenant's
 * own reports + outcomes; the license-gated engine report sits
 * alongside as the calibration footnote.
 */
export default function Analytics() {
  const [reports, setReports] = useState<ScoreReport[]>([]);
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [outcomes, setOutcomes] = useState<Record<string, string>>({});
  const [cal, setCal] = useState<CalibrationReport | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([
      fetch("/api/reports").then((x) => x.json()),
      fetch("/api/assessments").then((x) => x.json()),
      fetch("/api/outcomes").then((x) => x.json()),
      fetch("/api/calibration?tag=pilot").then((x) => x.json()),
    ])
      .then(([r, a, o, c]) => {
        if (r.error) setErr(r.error);
        setReports(r.reports ?? []);
        setAssessments(a.assessments ?? []);
        if (o.outcomes) {
          setOutcomes(
            Object.fromEntries(
              (o.outcomes as Outcome[]).map((x) => [
                x.assessment_id,
                x.decision,
              ]),
            ),
          );
        }
        if (c.type === "CalibrationReport") setCal(c);
      })
      .catch(() => setErr("engine unreachable"));
  }, []);

  const comps = reports.map(composite);
  const avg =
    comps.length === 0
      ? null
      : comps.reduce((a, b) => a + b, 0) / comps.length;
  const done = assessments.filter(
    (a) => a.status === "submitted" || a.status === "scored",
  ).length;
  const polish = reports.filter(
    (r) => verdict(r).cls === "fill-polish",
  ).length;

  const hiredIn = (lo: number, hi: number) => {
    const band = reports.filter((r) => {
      const c = composite(r);
      return c >= lo && c < hi;
    });
    const hired = band.filter(
      (r) => outcomes[r.assessment_id] === "hired",
    ).length;
    return { n: band.length, hired };
  };
  const top = hiredIn(0.65, 1.01);
  const bottom = hiredIn(0, 0.4);
  const lift =
    top.hired > 0 && bottom.n > 0
      ? (
          top.hired /
          top.n /
          Math.max(bottom.hired / bottom.n, 1 / (bottom.n * 10))
        ).toFixed(1)
      : null;

  const buckets = Array.from({ length: 9 }, (_, i) => {
    const lo = i / 10;
    return {
      lo,
      n: comps.filter((c) => c >= lo && c < lo + 0.1).length,
      polish: reports.filter(
        (r) =>
          verdict(r).cls === "fill-polish" &&
          composite(r) >= lo &&
          composite(r) < lo + 0.1,
      ).length,
    };
  });
  const maxBucket = Math.max(1, ...buckets.map((b) => b.n));
  const polishBucket = buckets.reduce(
    (m, b) => (b.polish > m.polish ? b : m),
    buckets[0],
  );

  return (
    <div className="app">
      <OpsNav />
      <main className="app-main">
        <header className="app-head">
          <div>
            <span className="kicker">
              Analytics · cohort · n={assessments.length}
            </span>
            <h1>
              The scores <em>earn</em> their meaning.
            </h1>
          </div>
          <div className="side">
            <button
              className="abtn"
              onClick={() => {
                const rows = [
                  "report_id,composite,verdict,result_tag,decision",
                  ...reports.map((r) =>
                    [
                      r.id,
                      composite(r).toFixed(2),
                      verdict(r).label,
                      r.result_tag,
                      outcomes[r.assessment_id] ?? "",
                    ].join(","),
                  ),
                ].join("\n");
                const blob = new Blob([rows], { type: "text/csv" });
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "redline-cohort.csv";
                a.click();
                URL.revokeObjectURL(url);
              }}
            >
              Export CSV
            </button>
          </div>
        </header>
        {err && (
          <p className="err" role="alert">
            error: {err}
          </p>
        )}

        <div className="stats">
          <div className="stat">
            <div className="card-label">cohort avg</div>
            <div className="value">{avg === null ? "—" : avg.toFixed(2)}</div>
            <div className="sub">{reports.length} scored</div>
          </div>
          <div className="stat">
            <div className="card-label">completion</div>
            <div className="value">
              {assessments.length === 0
                ? "—"
                : `${Math.round((done / assessments.length) * 100)}%`}
            </div>
            <div className="sub">
              {done} of {assessments.length} submitted
            </div>
          </div>
          <div className="stat">
            <div className="card-label">silent polish</div>
            <div className="value red">
              {reports.length === 0
                ? "—"
                : `${Math.round((polish / reports.length) * 100)}%`}
            </div>
            <div className="sub">no questions, no declared AI</div>
          </div>
          <div className="stat dark">
            <div className="card-label">score→hire lift</div>
            <div className="value">{lift ? `${lift}×` : "—"}</div>
            <div className="sub">
              top-band vs bottom-band hire rate
            </div>
          </div>
        </div>

        <div className="two-col" style={{ gridTemplateColumns: "1fr 1fr" }}>
          <section className="card">
            <div
              style={{ display: "flex", justifyContent: "space-between" }}
            >
              <div className="card-label">score distribution</div>
              <span className="dim mono" style={{ fontSize: "0.68rem" }}>
                n={reports.length} scored
              </span>
            </div>
            <div
              style={{
                display: "flex",
                alignItems: "flex-end",
                gap: "8px",
                height: "10rem",
                marginTop: "1.5rem",
              }}
            >
              {buckets.map((b) => (
                <div
                  key={b.lo}
                  style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "flex-end", height: "100%" }}
                  title={`${b.lo.toFixed(1)}–${(b.lo + 0.1).toFixed(1)}: ${b.n}`}
                >
                  <div
                    style={{
                      height: `${(b.n / maxBucket) * 100}%`,
                      minHeight: b.n ? "6px" : "3px",
                      background:
                        b === polishBucket && b.polish > 0
                          ? "var(--vermilion)"
                          : b.n
                            ? "var(--ink)"
                            : "var(--mist-deep)",
                      borderRadius: "3px 3px 0 0",
                    }}
                  />
                  <div
                    className="mono dim"
                    style={{ fontSize: "0.6rem", textAlign: "center", marginTop: "0.4rem" }}
                  >
                    {(b.lo + 0.1).toFixed(1)}
                  </div>
                </div>
              ))}
            </div>
            <p className="muted" style={{ fontSize: "0.72rem", marginTop: "1rem" }}>
              <span style={{ color: "var(--ink)" }}>■</span> scored band{" "}
              <span style={{ color: "var(--vermilion)" }}>■</span>{" "}
              silent-polish cluster
            </p>
          </section>

          <section className="card">
            <div
              style={{ display: "flex", justifyContent: "space-between" }}
            >
              <div className="card-label">
                outcome calibration · hired within 90d
              </div>
              <span className="dim mono" style={{ fontSize: "0.68rem" }}>
                {cal ? cal.result_tag : ""}
              </span>
            </div>
            <table className="tbl" style={{ marginTop: "1rem" }}>
              <thead>
                <tr>
                  <th>band</th>
                  <th>n</th>
                  <th>hired</th>
                  <th style={{ width: "40%" }}>rate</th>
                </tr>
              </thead>
              <tbody>
                {BANDS.map((b) => {
                  const { n, hired } = hiredIn(b.lo, b.hi);
                  const rate = n === 0 ? 0 : hired / n;
                  return (
                    <tr key={b.label}>
                      <td className="mono" style={{ fontSize: "0.76rem" }}>
                        {b.label}
                      </td>
                      <td className="num">{n}</td>
                      <td className="num">
                        {hired} · {Math.round(rate * 100)}%
                      </td>
                      <td>
                        <div className="sbar" style={{ margin: 0 }}>
                          <div className="track">
                            <div
                              className="fill"
                              style={{
                                width: `${rate * 100}%`,
                                background: b.tone,
                              }}
                            />
                          </div>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p className="muted" style={{ fontSize: "0.72rem", marginTop: "1rem" }}>
              {cal
                ? `engine calibration — mean hired ${cal.mean_score_hired.toFixed(2)} vs rejected ${cal.mean_score_rejected.toFixed(2)} · threshold ${cal.threshold} at ${(cal.threshold_accuracy * 100).toFixed(0)}% accuracy · ${cal.n_outcomes} outcomes`
                : "engine calibration report is license-gated — band rates above are computed from your recorded outcomes"}
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
