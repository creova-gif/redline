import type { Metadata } from "next";
import type { ReactNode } from "react";
import {
  Caveat,
  Instrument_Serif,
  Inter,
  JetBrains_Mono,
} from "next/font/google";
import "./globals.css";

const display = Instrument_Serif({
  weight: "400",
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--font-display",
});
const ui = Inter({ subsets: ["latin"], variable: "--font-ui" });
const mono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
});
const hand = Caveat({ subsets: ["latin"], variable: "--font-hand" });

export const metadata: Metadata = {
  title: "Redline — Hire on marks, not résumés",
  description:
    "Candidates mark up a flawed proposal. What they question, fix, and delegate to AI is what you score — chained into a tamper-evident audit trail.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body
        className={`${display.variable} ${ui.variable} ${mono.variable} ${hand.variable}`}
      >
        {children}
      </body>
    </html>
  );
}
