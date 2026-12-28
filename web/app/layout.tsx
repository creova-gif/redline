import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Redline — Hire on marks, not résumés",
  description:
    "Candidates mark up a flawed proposal. What they question, fix, and delegate to AI is what you score — chained into a tamper-evident audit trail.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
