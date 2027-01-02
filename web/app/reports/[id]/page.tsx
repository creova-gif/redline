"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { OpsNav } from "@/components/OpsNav";
import { composite, dim, percentile, verdict } from "@/lib/report";
import type {
  Assessment,
  AuditVerify,
  CalibrationReport,
  Candidate,
  FlawedProposal,
  Role,
  ScoreReport,
} from "@/lib/schema";

const DIMS: {
  key: "questioned" | "fixed" | "directed_ai";
  name: string;
  color: string;
  blurb: string;
}[] = [
  {
    key: "questioned",
    name: "Questioned",
    color: "var(--vermilion)",
    blurb: "planted flaws the candidate flagged",
  },
  {
    key: "fixed",
    name: "Fixed",
    color: "var(--ink)",
    blurb: "flaws rewritten or removed, not just noted",
  },
  {
    key: "directed_ai",
    name: "Directed AI",
    color: "var(--cobalt)",
    blurb: "declared prompts, then edits applied on top",
  },
];

/**
 * Employer score report (kit screen 02b). The evaluable unit is the
 * marks — each dimension carries its evidence; the audit attestation
 * proves the chain, the calibration card shows what the score means.
 */
export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<ScoreReport | null>(null);
  const [all, setAll] = useState<ScoreReport[]>([]);
  const [assessment, setAssessment] = useState<Assessment | null>(null);
  const [candidate, setCandidate] = useState("");
  const [role, setRole] = useState("");
  const [proposal, setProposal] = useState("");
  const [audit, setAudit] = useState<AuditVerify | null>(null);
  const [cal, setCal] = useState<CalibrationReport | null>(null);
  const [proof, setProof] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([
      fetch(`/api/reports/${id}`).then((x) => x.json()),
      fetch("/api/reports").then((x) => x.json()),
      fetch("/api/assessments").then((x) => x.json()),
      fetch("/api/candidates").then((x) => x.json()),
      fetch("/api/roles").then((x) => x.json()),
      fetch("/api/proposals").then((x) => x.json()),
      fetch("/api/audit").then((x) => x.json()),
      fetch("/api/calibration?tag=pilot").then((x) => x.json()),
    ])
      .then(([r, rs, a, c, ro, p, au, cal]) => {
        if (r.error) {
          setErr(r.error);
          return;
        }
        const rep = r as ScoreReport;
        setReport(rep);
        setAll(rs.reports ?? []);
        const asmts: Assessment[] = a.assessments ?? [];
        const asmt = asmts.find((x) => x.id === rep.assessment_id) ?? null;
        setAssessment(asmt);
        if (asmt) {
          setCandidate(
            (c.candidates ?? []).find(
              (x: Candidate) => x.id === asmt.candidate_id,
            )?.display_name ?? asmt.candidate_id,
          );
          setRole(
            (ro.roles ?? []).find((x: Role) => x.id === asmt.role_id)
              ?.title ?? asmt.role_id,
          );
          setProposal(
            (p.proposals ?? []).find(
              (x: FlawedProposal) => x.id === asmt.proposal_id,
            )?.title ?? asmt.proposal_id,
          );
        }
        if (au.type === "AuditVerify") setAudit(au);
        if (cal.type === "CalibrationReport") setCal(cal);
      })
      .catch(() => setErr("engine unreachable"));
  }, [id]);

  const mintProof = async () => {
    if (!report) return;
    setErr("");
    const res = await fetch("/api/share", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ report_id: report.id }),
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `share error ${res.status}`);
      return;
    }
    setProof(doc.path);
  };

  const exportRecord = () => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${report.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (err && !report) {
    return (
      <div className="app">
        <OpsNav />
        <main className="app-main">
          <p className="err" role="alert">
            {err}
          </p>
          <Link href="/reports" className="abtn">
            ← reports
          </Link>
        </main>
      </div>
    );
  }
  if (!report) {
    return (
      <div className="app">
        <OpsNav />
        <main className="app-main">
          <p className="muted">loading report…</p>
        </main>
      </div>
    );
  }

  const v = verdict(report);
  const comp = composite(report);
  const pct = percentile(report, all);
  const scoredEvent = audit?.events.find((e) => e.entity_id === report.id);
  const cohort = all.length;

  return (
    <div className="app">
      <OpsNav />
      <main className="app-main">
        <div className="two-col">
          <section className="card">
            <div className="card-label">
              score report · {proposal} · {role}
            </div>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "flex-start",
                gap: "1rem",
              }}
            >
              <div>
                <h2
                  style={{
                    fontFamily: "var(--display)",
                    fontWeight: 400,
                    fontSize: "2.4rem",
                    letterSpacing: "-0.02em",
                    margin: "0.2rem 0 0.8rem",
                  }}
                >
                  {candidate}
                </h2>
                <span className={`rtag ${v.cls}`}>{v.label}</span>{" "}
                <span className="dim mono" style={{ fontSize: "0.72rem" }}>
                  {report.rubric_version} · scored{" "}
                  {report.created_at.slice(0, 16).replace("T", " ")}
                </span>
              </div>
              <div style={{ textAlign: "right" }}>
                <div className="card-label">composite</div>
                <div
                  style={{
                    fontFamily: "var(--display)",
                    fontSize: "3.4rem",
                    lineHeight: 1,
                    letterSpacing: "-0.02em",
                  }}
                >
                  {comp.toFixed(2)}
                </div>
              </div>
            </div>

            <hr
              style={{
                border: "none",
                borderTop: "1px solid var(--paper-line)",
                margin: "1.5rem 0 0.5rem",
              }}
            />

            {DIMS.map((d) => {
              const s = dim(report, d.key);
              return (
                <div className="sbar" key={d.key}>
                  <div className="head">
                    <span className="name">{d.name}</span>
                    <span className="val">{s.score.toFixed(2)}</span>
                  </div>
                  <div className="track">
                    <div
                      className="fill"
                      style={{
                        width: `${Math.round(s.score * 100)}%`,
                        background: d.color,
                      }}
                    />
                  </div>
                  <div className="note">
                    {s.evidence.length > 0
                      ? `${d.blurb} — ${s.evidence.join(", ")}`
                      : `${d.blurb} — none recorded`}
                  </div>
                </div>
              );
            })}

            <hr
              style={{
                border: "none",
                borderTop: "1px solid var(--paper-line)",
                margin: "1.8rem 0 0.5rem",
              }}
            />
            <div
              className="row"
              style={{ display: "flex", justifyContent: "space-between" }}
            >
              <span className="card-label" style={{ margin: 0 }}>
                cohort context
              </span>
              <span className="mono" style={{ fontSize: "0.74rem" }}>
                top {Math.max(1, 100 - pct)}% of {cohort} scored
              </span>
            </div>
            <div className="band-track">
              <div className="band-marker" style={{ left: `${pct}%` }} />
            </div>
            <p className="muted" style={{ fontSize: "0.78rem", marginTop: "0.8rem" }}>
              Scores calibrate against recorded outcomes — edit
              performance, not the artifact, is the signal.
            </p>
          </section>

          <div className="rail">
            <section className="card">
              <div className="card-label">evidence</div>
              <ul className="evl">
                {DIMS.map((d) => {
                  const s = dim(report, d.key);
                  return (
                    <li key={d.key}>
                      <span
                        className={`b ${
                          d.key === "questioned"
                            ? "red"
                            : d.key === "directed_ai"
                              ? "blue"
                              : "ink"
                        }`}
                      />
                      <span>
                        <b>{d.name}</b>{" "}
                        {s.evidence.length > 0
                          ? `· ${s.evidence.join(", ")}`
                          : "· no marks recorded"}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </section>

            <section className="card dark">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div className="card-label" style={{ margin: 0 }}>
                  audit attestation
                </div>
                {audit && (
                  <span
                    className="rtag"
                    style={{
                      borderColor: audit.verified
                        ? "var(--seal)"
                        : "var(--vermilion-night)",
                      color: audit.verified
                        ? "var(--seal)"
                        : "var(--vermilion-night)",
                    }}
                  >
                    {audit.verified ? "verified" : "broken"}
                  </span>
                )}
              </div>
              <div style={{ marginTop: "1rem" }}>
                {scoredEvent ? (
                  <div className="mono" style={{ fontSize: "0.74rem", lineHeight: 1.9 }}>
                    {scoredEvent.action} · seq{" "}
                    {String(scoredEvent.seq).padStart(3, "0")}
                    <br />
                    digest {scoredEvent.digest.slice(0, 16)}… · chain{" "}
                    {audit?.verified ? "intact" : "broken"} · exportable
                  </div>
                ) : (
                  <div className="mono" style={{ fontSize: "0.74rem" }}>
                    no audit event on record
                  </div>
                )}
              </div>
              <div
                style={{
                  display: "flex",
                  gap: "0.6rem",
                  marginTop: "1.2rem",
                  flexWrap: "wrap",
                }}
              >
                <button className="abtn ghost mini" onClick={exportRecord}>
                  Export record
                </button>
                <button className="abtn primary mini" onClick={mintProof}>
                  Get proof-of-work link
                </button>
              </div>
              {proof && (
                <p
                  className="mono"
                  style={{
                    fontSize: "0.72rem",
                    color: "var(--cobalt-night)",
                    marginTop: "0.8rem",
                    wordBreak: "break-all",
                  }}
                >
                  <a href={proof} style={{ color: "inherit" }}>
                    {proof}
                  </a>
                </p>
              )}
            </section>

            <section className="card">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div className="card-label" style={{ margin: 0 }}>
                  calibration
                </div>
                <span className="mono" style={{ fontSize: "0.62rem", letterSpacing: "0.12em", color: "var(--cobalt)" }}>
                  {cal ? cal.result_tag.toUpperCase() : "LICENSE-GATED"}
                </span>
              </div>
              {cal ? (
                <>
                  <p style={{ fontSize: "0.84rem", margin: "0.8rem 0" }}>
                    Mean composite — hired{" "}
                    <b>{cal.mean_score_hired.toFixed(2)}</b> vs rejected{" "}
                    <b>{cal.mean_score_rejected.toFixed(2)}</b>; threshold{" "}
                    {cal.threshold} predicts the decision at{" "}
                    <b>{(cal.threshold_accuracy * 100).toFixed(0)}%</b>.
                  </p>
                  <div className="row">
                    <span className="k">Decisions recorded</span>
                    <span className="v">{cal.n_outcomes} outcomes</span>
                  </div>
                </>
              ) : (
                <p className="muted" style={{ fontSize: "0.8rem", margin: "0.8rem 0 0" }}>
                  Calibration needs the ATS_CALIBRATION license and
                  recorded outcomes — see <Link href="/analytics">Analytics</Link>.
                </p>
              )}
            </section>
          </div>
        </div>
        {err && (
          <p className="err" role="alert">
            {err}
          </p>
        )}
        {assessment && (
          <p className="muted mono" style={{ fontSize: "0.7rem", marginTop: "1.5rem" }}>
            {report.id} · {report.result_tag} data ·{" "}
            <Link href="/reports">← all reports</Link>
          </p>
        )}
      </main>
    </div>
  );
}
