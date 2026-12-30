"use client";

import { useCallback, useEffect, useState } from "react";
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
interface Recruiter {
  id: string;
  username: string;
  display_name: string;
  created_at: string;
  disabled_at: string | null;
}

export default function Pipeline() {
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [reports, setReports] = useState<ScoreReport[]>([]);
  const [proposals, setProposals] = useState<FlawedProposal[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [users, setUsers] = useState<Recruiter[]>([]);
  const [me, setMe] = useState("");
  const [newRole, setNewRole] = useState({ title: "", domain: "ops" });
  const [newCand, setNewCand] = useState({ name: "", ref: "" });
  const [newUser, setNewUser] = useState({
    username: "",
    name: "",
    password: "",
  });
  const [adding, setAdding] = useState<"" | "role" | "candidate" | "user">("");
  const [err, setErr] = useState("");
  const [invites, setInvites] = useState<
    Record<string, { path: string; tokenId: string; revoked?: boolean }>
  >({});
  const [proofs, setProofs] = useState<Record<string, string>>({});
  const [outcomes, setOutcomes] = useState<Record<string, string>>({});
  const [openReport, setOpenReport] = useState<string | null>(null);
  const [form, setForm] = useState({
    candidate_id: "",
    role_id: "",
    proposal_id: "",
    due_at: "",
  });
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const [a, r, p, o, ro, c, u, auth] = await Promise.all([
      fetch("/api/assessments").then((x) => x.json()),
      fetch("/api/reports").then((x) => x.json()),
      fetch("/api/proposals").then((x) => x.json()),
      fetch("/api/outcomes").then((x) => x.json()),
      fetch("/api/roles").then((x) => x.json()),
      fetch("/api/candidates").then((x) => x.json()),
      fetch("/api/users").then((x) => x.json()),
      fetch("/api/auth").then((x) => x.json()),
    ]);
    if (a.error) setErr(a.error);
    else setAssessments(a.assessments ?? []);
    if (r.reports) setReports(r.reports);
    if (p.proposals) setProposals(p.proposals);
    if (ro.roles) setRoles(ro.roles);
    if (c.candidates) setCandidates(c.candidates);
    if (u.users) setUsers(u.users);
    setMe(auth.mode === "recruiter" ? auth.username : "");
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

  const addUser = async () => {
    setErr("");
    const res = await fetch("/api/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: newUser.username,
        display_name: newUser.name,
        password: newUser.password,
      }),
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `user error ${res.status}`);
      return;
    }
    setUsers((us) => [...us, doc as Recruiter]);
    setNewUser({ username: "", name: "", password: "" });
    setAdding("");
  };

  const disableUser = async (username: string) => {
    setErr("");
    const res = await fetch(`/api/users/${username}`, {
      method: "DELETE",
    });
    const doc = await res.json();
    if (!res.ok) {
      setErr(doc.error ?? `disable error ${res.status}`);
      return;
    }
    setUsers((us) =>
      us.map((u) =>
        u.username === username ? { ...u, disabled_at: doc.disabled_at } : u,
      ),
    );
  };

  const signOut = async () => {
    await fetch("/api/auth", { method: "DELETE" });
    window.location.href = "/login";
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
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <main>
      <h1>REDLINE — Pipeline</h1>
      <p className="meta">
        Assign flawed proposals, send candidate links, read the marks.{" "}
        {me ? (
          <>
            signed in as <b>{me}</b> ·{" "}
          </>
        ) : (
          <>shared passphrase session · </>
        )}
        <button onClick={signOut}>sign out</button>
      </p>
      {err && (
          <p className="flaw-hint" role="alert">
            error: {err}
          </p>
        )}

      <section className="ops">
        <h2>assign</h2>
        <div className="toolbar">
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
          <button onClick={() => setAdding(adding === "candidate" ? "" : "candidate")}>
            + candidate
          </button>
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
          <button onClick={() => setAdding(adding === "role" ? "" : "role")}>
            + role
          </button>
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
            placeholder="due (ISO-8601)"
            value={form.due_at}
            onChange={(e) =>
              setForm((f) => ({ ...f, due_at: e.target.value }))
            }
          />
          <button
            className="primary"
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
        {adding === "candidate" && (
          <div className="toolbar" style={{ marginTop: "0.4rem" }}>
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
              className="primary"
              onClick={addCandidate}
              disabled={!newCand.name || !newCand.ref}
            >
              Add candidate
            </button>
          </div>
        )}
        {adding === "role" && (
          <div className="toolbar" style={{ marginTop: "0.4rem" }}>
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
              className="primary"
              onClick={addRole}
              disabled={!newRole.title}
            >
              Add role
            </button>
          </div>
        )}
      </section>

      <section className="ops">
        <h2>assessments — {assessments.length}</h2>
        {assessments.map((a) => {
          const rep = reportFor(a.id);
          return (
            <div className="op" key={a.id}>
              <span className="tag">{a.status}</span> {candFor(a.candidate_id)} ·{" "}
              {roleFor(a.role_id)} · {titleFor(a.proposal_id)} · due {a.due_at}
              {rep && (
                <>
                  {" "}
                  ·{" "}
                  {rep.scores
                    .map(
                      (s) => `${s.dimension} ${s.score.toFixed(2)}`,
                    )
                    .join(" / ")}{" "}
                  ({rep.result_tag})
                </>
              )}
              <div className="toolbar" style={{ marginTop: "0.4rem" }}>
                {a.status === "assigned" && (
                  <button onClick={() => mintInvite(a.id)}>
                    Mint invite link
                  </button>
                )}
                {rep && (
                  <>
                    <button
                      onClick={() =>
                        setOpenReport(
                          openReport === a.id ? null : a.id,
                        )
                      }
                    >
                      {openReport === a.id ? "Hide" : "Report"}
                    </button>
                    <button onClick={() => mintProof(rep.id, a.id)}>
                      Proof-of-work link
                    </button>
                    {outcomes[a.id] ? (
                      <span className="tag">
                        outcome: {outcomes[a.id]}
                      </span>
                    ) : (
                      <>
                        <button
                          onClick={() => recordOutcome(a.id, "hired")}
                        >
                          hired
                        </button>
                        <button
                          onClick={() => recordOutcome(a.id, "rejected")}
                        >
                          rejected
                        </button>
                      </>
                    )}
                  </>
                )}
              </div>
              {invites[a.id] && (
                <p className="flaw-hint">
                  candidate link:{" "}
                  <a href={invites[a.id].path}>{invites[a.id].path}</a>{" "}
                  (shown once){" "}
                  {invites[a.id].revoked ? (
                    <span className="rtag polish">revoked</span>
                  ) : (
                    <button onClick={() => revokeInvite(a.id)}>
                      revoke
                    </button>
                  )}
                </p>
              )}
              {proofs[a.id] && (
                <p className="flaw-hint">
                  public proof:{" "}
                  <a href={proofs[a.id]}>{proofs[a.id]}</a>
                </p>
              )}
              {openReport === a.id && rep && (
                <pre className="out">{JSON.stringify(rep, null, 2)}</pre>
              )}
            </div>
          );
        })}
        {assessments.length === 0 && (
          <p className="flaw-hint">no assessments yet — assign one above</p>
        )}
      </section>

      <section className="ops">
        <h2>team — {users.length}</h2>
        <div className="toolbar">
          <button onClick={() => setAdding(adding === "user" ? "" : "user")}>
            + recruiter
          </button>
        </div>
        {adding === "user" && (
          <div className="toolbar" style={{ marginTop: "0.4rem" }}>
            <input
              aria-label="recruiter username"
              placeholder="username"
              value={newUser.username}
              onChange={(e) =>
                setNewUser((u) => ({ ...u, username: e.target.value }))
              }
            />
            <input
              aria-label="recruiter display name"
              placeholder="display name"
              value={newUser.name}
              onChange={(e) =>
                setNewUser((u) => ({ ...u, name: e.target.value }))
              }
            />
            <input
              aria-label="recruiter password (10+ chars)"
              placeholder="password (10+ chars)"
              type="password"
              autoComplete="new-password"
              value={newUser.password}
              onChange={(e) =>
                setNewUser((u) => ({ ...u, password: e.target.value }))
              }
            />
            <button
              className="primary"
              onClick={addUser}
              disabled={
                !newUser.username ||
                !newUser.name ||
                newUser.password.length < 10
              }
            >
              Add recruiter
            </button>
          </div>
        )}
        {users.map((u) => (
          <div className="op" key={u.id}>
            {u.username} — {u.display_name}
            {u.disabled_at ? (
              <>
                {" "}
                <span className="rtag polish">disabled</span>
              </>
            ) : (
              <>
                {" "}
                <button onClick={() => disableUser(u.username)}>
                  disable
                </button>
              </>
            )}
          </div>
        ))}
        {users.length === 0 && (
          <p className="flaw-hint">
            no recruiter accounts yet — add one so audit events carry a
            name, or keep signing in with the shared passphrase
          </p>
        )}
      </section>
    </main>
  );
}
