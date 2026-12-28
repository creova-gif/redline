import Link from "next/link";
import type { ReactNode } from "react";

/** Marketing shell — paper register (DESIGN.md). */

export function MktNav() {
  return (
    <nav className="mkt-nav">
      <Link href="#main" className="skip-link">
        skip to content
      </Link>
      <Link href="/" className="wordmark">
        redline<em>.</em>
      </Link>
      <div className="links">
        <Link href="/product">product</Link>
        <Link href="/candidates">candidates</Link>
        <Link href="/pricing">pricing</Link>
        <Link href="/security">security</Link>
        <Link href="/demo" className="cta">
          try the demo
        </Link>
      </div>
    </nav>
  );
}

export function MktFooter() {
  return (
    <footer className="mkt-footer">
      <div className="inner">
        <span>
          redline — hire on <em>marks</em>, not résumés.
        </span>
        <div className="right">
          <Link href="/feedback">feedback</Link>
          <Link href="/privacy">privacy</Link>
          <Link href="/terms">terms</Link>
          <a href="mailto:hello@redline.work">contact</a>
        </div>
      </div>
    </footer>
  );
}

export function Strike({ children }: { children: ReactNode }) {
  return <span className="strike">{children}</span>;
}

export function MarginNote({ children }: { children: ReactNode }) {
  return <span className="margin-note">{children}</span>;
}
