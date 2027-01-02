"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { OpsNav } from "@/components/OpsNav";
import { composite, verdict } from "@/lib/report";
import type {
  Assessment,
  Candidate,
  Role,
  ScoreReport,
} from "@/lib/schema";

/** Reports index — every scored assessment in the cohort. */
export default function ReportsIndex() {
  const [reports, setReports] = useState<ScoreReport[]>([]);
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([
      fetch("/api/reports").then((x) => x.json()),
      fetch("/api/assessments").then((x) => x.json()),
      fetch("/api/candidates").then((x) => x.json()),
      fetch("/api/roles").then((x) => x.json()),
    ])
      .then(([r, a, c, ro]) => {
        if (r.error) setErr(r.error);
        setReports(r.reports ?? []);
        setAssessments(a.assessments ?? []);
        setCandidates(c.candidates ?? []);
        setRoles(ro.roles ?? []);
      })
      .catch(() => setErr("engine unreachable"));
  }, []);

  const candFor = (aid: string) => {
    const a = assessments.find((x) => x.id === aid);
    return a
      ? (candidates.find((c) => c.id === a.candidate_id)?.display_name ??
          a.candidate_id)
      : aid;
  };
  const roleFor = (aid: string) => {
    const a = assessments.find((x) => x.id === aid);
    return a ? (roles.find((r) => r.id === a.role_id)?.title ?? a.role_id) : "";
  };

  return (
    <div className="app">
      <OpsNav />
      <main className="app-main">
        <header className="app-head">
          <div>
            <span className="kicker">Score reports · rubric verdicts</span>
            <h1>
              {reports.length} <em>reports</em>
            </h1>
          </div>
        </header>
        {err && (
          <p className="err" role="alert">
            error: {err}
          </p>
        )}
        <section className="card" style={{ padding: 0 }}>
          <table className="tbl">
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Role</th>
                <th>Composite</th>
                <th>Result</th>
                <th>Scored</th>
                <th>Tag</th>
                <th style={{ textAlign: "right" }}></th>
              </tr>
            </thead>
            <tbody>
              {reports.map((r) => {
                const v = verdict(r);
                return (
                  <tr key={r.id}>
                    <td className="who">{candFor(r.assessment_id)}</td>
                    <td className="dim">{roleFor(r.assessment_id)}</td>
                    <td className="num">{composite(r).toFixed(2)}</td>
                    <td>
                      <span className={`rtag ${v.cls}`}>{v.label}</span>
                    </td>
                    <td className="dim">{r.created_at.slice(0, 10)}</td>
                    <td>
                      <span className="rtag">{r.result_tag}</span>
                    </td>
                    <td style={{ textAlign: "right" }}>
                      <Link className="abtn mini" href={`/reports/${r.id}`}>
                        open →
                      </Link>
                    </td>
                  </tr>
                );
              })}
              {reports.length === 0 && (
                <tr>
                  <td colSpan={7} className="dim">
                    no scored reports yet — reports appear when a
                    submitted assessment is scored
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </main>
    </div>
  );
}
