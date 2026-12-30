"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [mode, setMode] = useState<"account" | "passphrase">("account");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [passphrase, setPassphrase] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const res = await fetch("/api/auth", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        ...(mode === "account"
          ? { username, password }
          : { passphrase }),
        next: params.get("next") ?? "/pipeline",
      }),
    });
    const data = await res.json();
    setBusy(false);
    if (!res.ok) {
      setError(data.error ?? "login failed");
      return;
    }
    router.push(data.next);
  }

  return (
    <div className="mkt">
      <main className="mkt-main" id="main">
        <section className="mkt-hero">
          <h1>
            Employer <em>sign in</em>.
          </h1>
          <p className="lede">
            Your recruiter account — every action lands in the audit
            chain under your name. Candidates don&apos;t sign in; their
            invite link is the credential.
          </p>
          <form onSubmit={submit} className="mkt-login">
            {mode === "account" ? (
              <>
                <label htmlFor="username">username</label>
                <input
                  id="username"
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoComplete="username"
                  required
                />
                <label htmlFor="password">password</label>
                <input
                  id="password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />
              </>
            ) : (
              <>
                <label htmlFor="passphrase">dashboard passphrase</label>
                <input
                  id="passphrase"
                  type="password"
                  value={passphrase}
                  onChange={(e) => setPassphrase(e.target.value)}
                  autoComplete="current-password"
                  required
                />
              </>
            )}
            <button className="mkt-btn solid" disabled={busy}>
              {busy ? "checking…" : "Open the pipeline"}
            </button>
          </form>
          <p className="lede">
            <button
              type="button"
              className="mkt-btn"
              onClick={() =>
                setMode(mode === "account" ? "passphrase" : "account")
              }
            >
              {mode === "account"
                ? "Use the shared passphrase instead"
                : "Use a recruiter account instead"}
            </button>
          </p>
          {error && (
            <p className="mkt-error" role="alert">
              {error}
            </p>
          )}
        </section>
      </main>
    </div>
  );
}

export default function Login() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
