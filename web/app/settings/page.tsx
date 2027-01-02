"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { OpsNav } from "@/components/OpsNav";

interface Recruiter {
  id: string;
  username: string;
  display_name: string;
  created_at: string;
  disabled_at: string | null;
}

/**
 * Settings — team & deployment (kit screen 04c). Recruiter accounts
 * carry audit attribution; the deployment card shows honest facts —
 * self-hosted, no billing layer.
 */
export default function Settings() {
  const [users, setUsers] = useState<Recruiter[]>([]);
  const [me, setMe] = useState("");
  const [newUser, setNewUser] = useState({
    username: "",
    name: "",
    password: "",
  });
  const [adding, setAdding] = useState(false);
  const [err, setErr] = useState("");

  const refresh = useCallback(async () => {
    const [u, auth] = await Promise.all([
      fetch("/api/users").then((x) => x.json()),
      fetch("/api/auth").then((x) => x.json()),
    ]);
    if (u.error) setErr(u.error);
    else setUsers(u.users ?? []);
    setMe(auth.mode === "recruiter" ? auth.username : "");
  }, []);

  useEffect(() => {
    refresh().catch(() => setErr("engine unreachable"));
  }, [refresh]);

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
    setAdding(false);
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

  const active = users.filter((u) => !u.disabled_at);

  return (
    <div className="app">
      <OpsNav />
      <main className="app-main" style={{ display: "flex", gap: "3rem" }}>
        <nav className="side-nav">
          <span>General</span>
          <span className="on">Team &amp; billing</span>
          <span>Integrations</span>
          <Link href="/security">Security</Link>
          <Link href="/audit">Audit log</Link>
        </nav>

        <div style={{ flex: 1 }}>
          <header className="app-head">
            <div>
              <span className="kicker">settings</span>
              <h1>Team &amp; billing.</h1>
            </div>
          </header>
          {err && (
            <p className="err" role="alert">
              error: {err}
            </p>
          )}

          <div className="two-col">
            <section className="card" style={{ padding: 0 }}>
              <div
                className="row"
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "1.1rem 1.75rem",
                  borderBottom: "1px solid var(--paper-line)",
                }}
              >
                <span className="card-label" style={{ margin: 0 }}>
                  members · {active.length}
                </span>
                <button
                  className="abtn dark mini"
                  onClick={() => setAdding(!adding)}
                >
                  + Invite member
                </button>
              </div>
              {adding && (
                <div
                  className="field-row"
                  style={{
                    padding: "1rem 1.75rem",
                    borderBottom: "1px solid var(--paper-line)",
                  }}
                >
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
                    className="abtn primary mini"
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
                <div
                  key={u.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "1rem",
                    padding: "1rem 1.75rem",
                    borderBottom: "1px solid var(--paper-line)",
                  }}
                >
                  <span
                    className="avatar"
                    style={{
                      width: "2rem",
                      height: "2rem",
                      borderRadius: "999px",
                      background: u.username === me ? "var(--night)" : "var(--cobalt)",
                      color: "#fff",
                      display: "grid",
                      placeItems: "center",
                      fontSize: "0.68rem",
                      fontWeight: 600,
                    }}
                  >
                    {(u.display_name || u.username)
                      .split(/[\s._-]+/)
                      .map((w) => w[0])
                      .join("")
                      .slice(0, 2)
                      .toUpperCase()}
                  </span>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: "0.88rem" }}>
                      {u.display_name || u.username}
                      {u.username === me && " — you"}
                    </div>
                    <div className="dim" style={{ fontSize: "0.76rem" }}>
                      {u.username}
                    </div>
                  </div>
                  {u.disabled_at ? (
                    <span className="rtag polish">disabled</span>
                  ) : (
                    <>
                      <span className="rtag fill-ink">
                        {u.username === me ? "owner" : "reviewer"}
                      </span>
                      {u.username !== me && (
                        <button
                          className="abtn mini"
                          onClick={() => disableUser(u.username)}
                        >
                          disable
                        </button>
                      )}
                    </>
                  )}
                </div>
              ))}
              {users.length === 0 && (
                <p className="dim" style={{ padding: "1.2rem 1.75rem", fontSize: "0.82rem" }}>
                  no recruiter accounts yet — add one so audit events
                  carry a name, or keep signing in with the shared
                  passphrase
                </p>
              )}
            </section>

            <div className="rail">
              <section className="card dark">
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "baseline",
                  }}
                >
                  <div className="card-label" style={{ margin: 0 }}>
                    plan
                  </div>
                  <span className="mono dim" style={{ fontSize: "0.68rem" }}>
                    self-hosted
                  </span>
                </div>
                <div
                  style={{
                    fontFamily: "var(--display)",
                    fontSize: "2.4rem",
                    margin: "0.6rem 0",
                  }}
                >
                  Design partner
                </div>
                <div className="row">
                  <span className="k">Recruiters</span>
                  <span className="v">{active.length} active</span>
                </div>
                <div className="row">
                  <span className="k">Proof pages</span>
                  <span className="v">unmetered</span>
                </div>
                <div className="row">
                  <span className="k">Audit trail</span>
                  <span className="v">tamper-evident</span>
                </div>
              </section>

              <section className="card">
                <div className="card-label">api key</div>
                <p className="mono" style={{ fontSize: "0.78rem", margin: "0.4rem 0" }}>
                  rlk_…{" "}
                  <span style={{ color: "var(--cobalt)" }}>
                    held server-side
                  </span>
                </p>
                <p className="muted" style={{ fontSize: "0.74rem", margin: 0 }}>
                  tenant key lives in server env only — never in the
                  browser. Rotate via <code>srv provision</code>.
                </p>
              </section>

              <section className="card">
                <div className="card-label">session</div>
                <p className="muted" style={{ fontSize: "0.78rem", margin: 0 }}>
                  {me
                    ? `signed in as ${me} — audit events attribute to you`
                    : "shared dashboard session — add a recruiter account for named attribution"}
                </p>
              </section>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
