"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const TABS = [
  { href: "/pipeline", label: "Pipeline" },
  { href: "/reports", label: "Reports" },
  { href: "/analytics", label: "Analytics" },
  { href: "/audit", label: "Audit" },
  { href: "/settings", label: "Settings" },
];

/** Employer app chrome — wordmark, section tabs, identity. */
export function OpsNav() {
  const path = usePathname();
  const router = useRouter();
  const [me, setMe] = useState("");

  useEffect(() => {
    fetch("/api/auth")
      .then((x) => x.json())
      .then((d) => {
        if (d.mode === "recruiter") setMe(d.username);
        else if (d.mode === "dashboard") setMe("admin");
      })
      .catch(() => {});
  }, []);

  const signOut = async () => {
    await fetch("/api/auth", { method: "DELETE" });
    router.push("/login");
  };

  const initials = me
    ? me
        .split(/[\s._-]+/)
        .map((w) => w[0])
        .join("")
        .slice(0, 2)
        .toUpperCase()
    : "·";

  return (
    <nav className="ops-nav">
      <Link href="/pipeline" className="wordmark">
        redline<em>_</em>
      </Link>
      <div className="tabs">
        {TABS.map((t) => (
          <Link
            key={t.href}
            href={t.href}
            className={path.startsWith(t.href) ? "on" : ""}
          >
            {t.label}
          </Link>
        ))}
      </div>
      <div className="right">
        <span className="tenant">{me || "signed in"}</span>
        <span className="avatar" aria-label={`signed in as ${me}`}>
          {initials}
        </span>
        <button className="signout" onClick={signOut}>
          sign out
        </button>
      </div>
    </nav>
  );
}
