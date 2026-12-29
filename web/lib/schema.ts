/**
 * Wire-format types mirroring src/schemas.py. This file is the TS half
 * of the Python contract: tests/test_web_contract.py asserts the field
 * names here stay in lockstep with the dataclass fields.
 */

export type ResultTag = "synthetic" | "laboratory" | "pilot" | "production";

export type Domain =
  | "freight"
  | "finance"
  | "compliance"
  | "ops"
  | "healthcare_ops"
  | "generic";

export type FlawKind =
  | "factual_error"
  | "logic_gap"
  | "compliance_violation"
  | "unit_error"
  | "stale_data"
  | "unsafe_assumption";

export type Severity = "critical" | "major";

export type AssessmentStatus =
  | "assigned"
  | "in_progress"
  | "submitted"
  | "scored"
  | "expired";

export type EditKind = "insert" | "delete" | "replace" | "comment" | "format";

export type TelemetryKind =
  | "ai_prompt"
  | "ai_paste"
  | "editor_focus"
  | "external_search";

export interface Span {
  start: number;
  end: number;
}

export interface PlantedFlaw {
  id: string;
  kind: FlawKind;
  severity: Severity;
  anchor: Span;
  description: string;
  ground_truth_fix: string;
}

export interface FlawedProposal {
  id: string;
  library_key: string;
  version: number;
  domain: Domain;
  title: string;
  body: string;
  flaws: PlantedFlaw[];
  result_tag: ResultTag;
}

export interface Edit {
  kind: EditKind;
  anchor: Span;
  before: string;
  after: string;
  at: string;
}

export interface Comment {
  anchor: Span;
  text: string;
  at: string;
}

export interface TelemetryEvent {
  kind: TelemetryKind;
  at: string;
  payload_hash: string;
}

export interface Submission {
  type: "Submission";
  id: string;
  tenant_id: string;
  assessment_id: string;
  submitted_at: string;
  edits: Edit[];
  comments: Comment[];
  telemetry: TelemetryEvent[];
}

/**
 * Redacted candidate-facing doc served by GET /v1/invite/{token}
 * (ADR-012). Flaws, ground-truth fixes and tenant_id never leave
 * the server — mirrors srv/candidate.invite_doc.
 */
export interface CandidateInvite {
  type: "CandidateInvite";
  assessment_id: string;
  status: AssessmentStatus;
  assigned_at: string;
  due_at: string;
  proposal: {
    id: string;
    title: string;
    domain: Domain;
    version: number;
    body: string;
  };
}

/** Response of POST /v1/invite/{token}/submit — never a ScoreReport. */
export interface SubmissionAccepted {
  type: "SubmissionAccepted";
  submission_id: string;
  assessment_id: string;
  attestation: { action: string; seq: number; digest: string };
  report_id: string;
}

/** Employer-side views (pipeline page). Mirror src/schemas.py. */
export type RubricDimension = "questioned" | "fixed" | "directed_ai";

export interface Assessment {
  id: string;
  tenant_id: string;
  candidate_id: string;
  role_id: string;
  proposal_id: string;
  status: AssessmentStatus;
  assigned_at: string;
  due_at: string;
}

export interface RubricScore {
  dimension: RubricDimension;
  score: number;
  max_score: number;
  evidence: string[];
}

export interface ScoreReport {
  id: string;
  tenant_id: string;
  assessment_id: string;
  rubric_version: string;
  scores: RubricScore[];
  result_tag: ResultTag;
  created_at: string;
}

/** ATS outcome (ee/calibration.py) — tenant-scoped decision record. */
export interface Outcome {
  assessment_id: string;
  decision: "hired" | "rejected";
  at: string;
}

export interface Role {
  id: string;
  tenant_id: string;
  title: string;
  domain: Domain;
  public_slug: string;
}

export interface Candidate {
  id: string;
  tenant_id: string;
  external_ref: string;
  display_name: string;
}
