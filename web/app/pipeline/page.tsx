"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { OpsNav } from "@/components/OpsNav";
import { composite, dim, verdict } from "@/lib/report";
import type {
  Assessment,
  Candidate,
  Domain,
  FlawedProposal,
  Outcome,
  Role,
  ScoreReport,
} from "@/lib/schema";

/**
 * Employer pipeline — the other half of the loop (ADR-011/012).
 * List assessments, assign new work, mint candidate invite links,
 * read score reports, mint proof-of-work share links. Every call
 * rides server-side proxies; the browser holds no credential.
 */
const STATUS_LABEL: Record<string, { label: string; dot: string }> = {
  assigned: { label: "Sent", dot: "" },
  in_progress: { label: "Editing", dot: "warn" },
  submitted: { label: "Submitted", dot: "warn" },
  scored: { label: "Scored", dot: "on" },
  expired: { label: "Expired", dot: "" },
};

export default function Pipeline() {
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [reports, setReports] = useState<ScoreReport[]>([]);
  const [proposals, setProposals] = useState<FlawedProposal[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [newRole, setNewRole] = useState({ title: "", domain: "ops" });
  const [newCand, setNewCand] = useState({ name: "", ref: "" });
  const [adding, setAdding] = useState<"" | "role" | "candidate">("");
  const [composing, setComposing] = useState(false);
  const [err, setErr] = useState("");
  const [invites, setInvites] = useState<
    Record<string, { path: string; tokenId: string; revoked?: boolean }>
  >({});
  const [proofs, setProofs] = useState<Record<string, string>>({});
  const [outcomes, setOutcomes] = useState<Record<string, string>>({});
  const [form, setForm] = useState({
    candidate_id: "",
    role_id: "",
    proposal_id: "",
    due_at: "",
  });
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const [a, r, p, o, ro, c] = await Promise.all([
      fetch("/api/assessments").then((x) => x.json()),
      fetch("/api/reports").then((x) => x.json()),
      fetch("/api/proposals").then((x) => x.json()),
      fetch("/api/outcomes").then((x) => x.json()),
      fetch("/api/roles").then((x) => x.json()),
      fetch("/api/candidates").then((x) => x.json()),
    ]);
    if (a.error) setErr(a.error);
    else setAssessments(a.assessments ?? []);
    if (r.reports) setReports(r.reports);
    if (p.proposals) setProposals(p.proposals);
    if (ro.roles) setRoles(ro.roles);
    if (c.candidates) setCandidates(c.candidates);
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
  }, []);

  useEffect(() => {
    refresh().catch(() => setErr("engine unreachable"));
  }, [refresh]);

  const reportFor = (aid: string) =>
    reports.find((r) => r.assessment_id === aid);
  const titleFor = (pid: string) =>
    proposals.find((p) => p.id === pid)?.title ?? pid;
  const candFor = (cid: string) =>
    candidates.find((c) => c.id === cid)?.display_name ?? cid;
  const roleFor = (rid: string) =>
    roles.find((r) => r.id === rid)?.title ?? rid;

  const mintInvite = async (aid: string) => {
    setErr("");
    const res = await fetch(`/api/assessments/${aid}/invite`, {
      method: "POST",
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `invite error ${res.status}`);
      return;
    }
    setInvites((m) => ({
      ...m,
      [aid]: { path: doc.path, tokenId: doc.token_id },
    }));
  };

  const revokeInvite = async (aid: string) => {
    setErr("");
    const inv = invites[aid];
    if (!inv) return;
    const res = await fetch(
      `/api/assessments/${aid}/invite/${inv.tokenId}`,
      { method: "DELETE" },
    );
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `revoke error ${res.status}`);
      return;
    }
    setInvites((m) => ({ ...m, [aid]: { ...inv, revoked: true } }));
  };

  const mintProof = async (rid: string, aid: string) => {
    setErr("");
    const res = await fetch("/api/share", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ report_id: rid }),
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `share error ${res.status}`);
      return;
    }
    setProofs((m) => ({ ...m, [aid]: doc.path }));
  };

  const recordOutcome = async (aid: string, decision: string) => {
    setErr("");
    const res = await fetch("/api/outcomes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ assessment_id: aid, decision }),
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `outcome error ${res.status}`);
      return;
    }
    setOutcomes((m) => ({ ...m, [aid]: decision }));
  };

  const addRole = async () => {
    setErr("");
    const res = await fetch("/api/roles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(newRole),
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `role error ${res.status}`);
      return;
    }
    setRoles((rs) => [...rs, doc as Role]);
    setForm((f) => ({ ...f, role_id: doc.id }));
    setNewRole({ title: "", domain: "ops" });
    setAdding("");
  };

  const addCandidate = async () => {
    setErr("");
    const res = await fetch("/api/candidates", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        display_name: newCand.name,
        external_ref: newCand.ref,
      }),
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `candidate error ${res.status}`);
      return;
    }
    setCandidates((cs) => [...cs, doc as Candidate]);
    setForm((f) => ({ ...f, candidate_id: doc.id }));
    setNewCand({ name: "", ref: "" });
    setAdding("");
  };

  const assign = async () => {
    setBusy(true);
    setErr("");
    try {
      const res = await fetch("/api/assessments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          assigned_at: new Date().toISOString(),
        }),
      });
      const doc = await res.json();
      if (!res.ok) {
        setErr(doc.error ?? `assign error ${res.status}`);
        return;
      }
      setForm({ candidate_id: "", role_id: "", proposal_id: "", due_at: "" });
      setComposing(false);
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  const scored = reports.length;
  const median =
    scored === 0
      ? null
      : composite(
          [...reports].sort((a, b) => composite(a) - composite(b))[
            Math.floor((scored - 1) / 2)
          ],
        );
  const polishCount = reports.filter(
    (r) => verdict(r).cls === "fill-polish",
  ).length;

  return (
    <div className="app">
      <OpsNav />
      <main className="app-main">
        <header className="app-head">
          <div>
            <span className="kicker">Pipeline · work-sample cohort</span>
            <h1>
              {assessments.length} assessments, <em>{scored} scored</em>
            </h1>
          </div>
          <div className="side">
            <button
              className="abtn dark"
              onClick={() => setComposing(!composing)}
            >
              + New assessment
            </button>
          </div>
        </header>
        {err && (
          <p className="err" role="alert">
            error: {err}
          </p>
        )}

        {composing && (
          <section className="card" style={{ marginBottom: "1.5rem" }}>
            <div className="card-label">new assessment</div>
            <div className="field-row">
              <select
                aria-label="candidate"
                value={form.candidate_id}
                onChange={(e) =>
                  setForm((f) => ({ ...f, candidate_id: e.target.value }))
                }
              >
                <option value="">pick a candidate…</option>
                {candidates.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.display_name} ({c.external_ref})
                  </option>
                ))}
              </select>
              <button
                className="abtn mini"
                onClick={() =>
                  setAdding(adding === "candidate" ? "" : "candidate")
                }
              >
                + candidate
              </button>
            </div>
            {adding === "candidate" && (
              <div className="field-row">
                <input
                  aria-label="candidate name"
                  placeholder="display name"
                  value={newCand.name}
                  onChange={(e) =>
                    setNewCand((c) => ({ ...c, name: e.target.value }))
                  }
                />
                <input
                  aria-label="candidate external reference"
                  placeholder="ATS ref / email"
                  value={newCand.ref}
                  onChange={(e) =>
                    setNewCand((c) => ({ ...c, ref: e.target.value }))
                  }
                />
                <button
                  className="abtn mini primary"
                  onClick={addCandidate}
                  disabled={!newCand.name || !newCand.ref}
                >
                  Add candidate
                </button>
              </div>
            )}
            <div className="field-row">
              <select
                aria-label="role"
                value={form.role_id}
                onChange={(e) =>
                  setForm((f) => ({ ...f, role_id: e.target.value }))
                }
              >
                <option value="">pick a role…</option>
                {roles.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title} ({r.domain})
                  </option>
                ))}
              </select>
              <button
                className="abtn mini"
                onClick={() => setAdding(adding === "role" ? "" : "role")}
              >
                + role
              </button>
            </div>
            {adding === "role" && (
              <div className="field-row">
                <input
                  aria-label="role title"
                  placeholder="role title"
                  value={newRole.title}
                  onChange={(e) =>
                    setNewRole((r) => ({ ...r, title: e.target.value }))
                  }
                />
                <select
                  aria-label="role domain"
                  value={newRole.domain}
                  onChange={(e) =>
                    setNewRole((r) => ({
                      ...r,
                      domain: e.target.value as Domain,
                    }))
                  }
                >
                  {(
                    [
                      "ops",
                      "freight",
                      "finance",
                      "compliance",
                      "healthcare_ops",
                      "generic",
                    ] as Domain[]
                  ).map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
                <button
                  className="abtn mini primary"
                  onClick={addRole}
                  disabled={!newRole.title}
                >
                  Add role
                </button>
              </div>
            )}
            <div className="field-row">
              <select
                aria-label="flawed proposal"
                value={form.proposal_id}
                onChange={(e) =>
                  setForm((f) => ({ ...f, proposal_id: e.target.value }))
                }
              >
                <option value="">pick a flawed proposal…</option>
                {proposals.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title} ({p.domain} · v{p.version} · {p.flaws.length}{" "}
                    flaws)
                  </option>
                ))}
              </select>
              <input
                aria-label="due date (ISO-8601)"
                placeholder="due (ISO-8601, e.g. 2027-02-01T00:00:00Z)"
                value={form.due_at}
                onChange={(e) =>
                  setForm((f) => ({ ...f, due_at: e.target.value }))
                }
              />
              <button
                className="abtn primary"
                onClick={assign}
                disabled={
                  busy ||
                  !form.candidate_id ||
                  !form.role_id ||
                  !form.proposal_id ||
                  !form.due_at
                }
              >
                Assign
              </button>
            </div>
          </section>
        )}

        <section className="card" style={{ padding: 0 }}>
          <table className="tbl">
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Status</th>
                <th>Questioned</th>
                <th>Fixed</th>
                <th>Directed AI</th>
                <th>Result</th>
                <th style={{ textAlign: "right" }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {assessments.map((a) => {
                const rep = reportFor(a.id);
                const v = rep ? verdict(rep) : null;
                const st = STATUS_LABEL[a.status] ?? STATUS_LABEL.assigned;
                return (
                  <tr key={a.id}>
                    <td>
                      <div className="who">{candFor(a.candidate_id)}</div>
                      <div className="dim">
                        {roleFor(a.role_id)} · {titleFor(a.proposal_id)}
                      </div>
                    </td>
                    <td>
                      <span className={`dot ${st.dot}`} />
                      {st.label}
                      <div className="dim">due {a.due_at.slice(0, 10)}</div>
                    </td>
                    {rep ? (
                      <>
                        <td className="num red">
                          {dim(rep, "questioned").score.toFixed(2)}
                        </td>
                        <td className="num">
                          {dim(rep, "fixed").score.toFixed(2)}
                        </td>
                        <td className="num blue">
                          {dim(rep, "directed_ai").score.toFixed(2)}
                        </td>
                        <td>
                          <span className={`rtag ${v?.cls}`}>
                            {v?.label}
                          </span>
                        </td>
                      </>
                    ) : (
                      <>
                        <td className="dim">—</td>
                        <td className="dim">—</td>
                        <td className="dim">—</td>
                        <td>
                          <span className="rtag dashed">{st.label}</span>
                        </td>
                      </>
                    )}
                    <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                      {a.status === "assigned" && !invites[a.id] && (
                        <button
                          className="abtn mini"
                          onClick={() => mintInvite(a.id)}
                        >
                          invite link
                        </button>
                      )}
                      {rep && (
                        <>
                          {" "}
                          <Link
                            className="abtn mini"
                            href={`/reports/${rep.id}`}
                          >
                            report
                          </Link>{" "}
                          <button
                            className="abtn mini"
                            onClick={() => mintProof(rep.id, a.id)}
                          >
                            proof
                          </button>{" "}
                          {outcomes[a.id] ? (
                            <span className="rtag fill-ink">
                              {outcomes[a.id]}
                            </span>
                          ) : (
                            <>
                              <button
                                className="abtn mini"
                                onClick={() => recordOutcome(a.id, "hired")}
                              >
                                hired
                              </button>{" "}
                              <button
                                className="abtn mini"
                                onClick={() =>
                                  recordOutcome(a.id, "rejected")
                                }
                              >
                                rejected
                              </button>
                            </>
                          )}
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
              {assessments.length === 0 && (
                <tr>
                  <td colSpan={7} className="dim">
                    no assessments yet — assign one above
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>

        {Object.values(invites).some((i) => i.path) ||
        Object.keys(proofs).length > 0 ? (
          <section className="card" style={{ marginTop: "1rem" }}>
            <div className="card-label">live links — shown once</div>
            {assessments.map((a) => (
              <div key={a.id}>
                {invites[a.id] && (
                  <p className="dim" style={{ fontSize: "0.78rem" }}>
                    {candFor(a.candidate_id)} · candidate link:{" "}
                    <a href={invites[a.id].path}>{invites[a.id].path}</a>{" "}
                    {invites[a.id].revoked ? (
                      <span className="rtag polish">revoked</span>
                    ) : (
                      <button
                        className="abtn mini"
                        onClick={() => revokeInvite(a.id)}
                      >
                        revoke
                      </button>
                    )}
                  </p>
                )}
                {proofs[a.id] && (
                  <p className="dim" style={{ fontSize: "0.78rem" }}>
                    {candFor(a.candidate_id)} · public proof:{" "}
                    <a href={proofs[a.id]}>{proofs[a.id]}</a>
                  </p>
                )}
              </div>
            ))}
          </section>
        ) : null}

        <div className="stats">
          <div className="stat">
            <div className="card-label">median composite</div>
            <div className="value">
              {median === null ? "—" : median.toFixed(2)}
            </div>
            <div className="sub">
              {scored} scored · cohort n={assessments.length}
            </div>
          </div>
          <div className="stat">
            <div className="card-label">silent-polish rate</div>
            <div className="value red">
              {scored === 0
                ? "—"
                : `${Math.round((polishCount / scored) * 100)}%`}
            </div>
            <div className="sub">
              edited or idled with no questions asked
            </div>
          </div>
          <div className="stat dark">
            <div className="card-label">calibration</div>
            <div className="value">{Object.keys(outcomes).length}</div>
            <div className="sub">
              outcomes recorded · feeds{" "}
              <Link href="/analytics" style={{ color: "inherit" }}>
                Analytics →
              </Link>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
