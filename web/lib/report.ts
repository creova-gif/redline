import type { RubricDimension, ScoreReport } from "@/lib/schema";

/** Composite = mean of the three rubric dimensions (each 0–1). */
export function composite(r: ScoreReport): number {
  if (r.scores.length === 0) return 0;
  return r.scores.reduce((a, s) => a + s.score, 0) / r.scores.length;
}

export function dim(
  r: ScoreReport,
  d: RubricDimension,
): { score: number; evidence: string[] } {
  const s = r.scores.find((x) => x.dimension === d);
  return { score: s?.score ?? 0, evidence: s?.evidence ?? [] };
}

export type Verdict = {
  label: string;
  cls: string;
};

/**
 * Verdict chip from the composite band. A score of zero on both
 * questioned and directed-AI means the candidate edited (or didn't)
 * without ever flagging a flaw — the silent-polish signature the
 * instrument exists to catch.
 */
export function verdict(r: ScoreReport): Verdict {
  const q = dim(r, "questioned").score;
  const ai = dim(r, "directed_ai").score;
  const c = composite(r);
  if (q === 0 && ai === 0) {
    return { label: "silent polish", cls: "fill-polish" };
  }
  if (c >= 0.85) return { label: "strong — advance", cls: "fill-strong" };
  if (c >= 0.5) return { label: "partial — review", cls: "review" };
  return { label: "weak — hold", cls: "" };
}

/** Percentile rank of composite among a cohort of reports (0–100). */
export function percentile(r: ScoreReport, cohort: ScoreReport[]): number {
  if (cohort.length <= 1) return 100;
  const c = composite(r);
  const below = cohort.filter((x) => composite(x) < c).length;
  return Math.round((below / (cohort.length - 1)) * 100);
}
