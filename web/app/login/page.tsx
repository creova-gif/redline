"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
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
        passphrase,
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
            The shared dashboard passphrase — the same one ops handed
            your team. Candidates don't sign in; their invite link is
            the credential.
          </p>
          <form onSubmit={submit} className="mkt-login">
            <label htmlFor="passphrase">dashboard passphrase</label>
            <input
              id="passphrase"
              type="password"
              value={passphrase}
              onChange={(e) => setPassphrase(e.target.value)}
              autoComplete="current-password"
              required
            />
            <button className="mkt-btn solid" disabled={busy}>
              {busy ? "checking…" : "Open the pipeline"}
            </button>
          </form>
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
