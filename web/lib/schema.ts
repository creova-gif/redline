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
