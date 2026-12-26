/**
 * Submission ops accumulator — the candidate-side write model.
 * Captures edits, comments, and AI telemetry into the exact JSON the
 * Python engine ingests (src/schemas.Submission).
 *
 * AI payload contents are never stored: only SHA-256 hashes, matching
 * the THREAT_MODEL privacy contract in core schemas.
 */
import type {
  Comment,
  Edit,
  EditKind,
  Span,
  Submission,
  TelemetryEvent,
  TelemetryKind,
} from "./schema";

export function selectionOffsets(container: HTMLElement): Span | null {
  const sel = window.getSelection();
  if (!sel || sel.isCollapsed || sel.rangeCount === 0) return null;
  const range = sel.getRangeAt(0);
  if (!container.contains(range.startContainer)) return null;
  const pre = range.cloneRange();
  pre.selectNodeContents(container);
  pre.setEnd(range.startContainer, range.startOffset);
  const start = pre.toString().length;
  const end = start + range.toString().length;
  return end > start ? { start, end } : null;
}

export class OpsAccumulator {
  edits: Edit[] = [];
  comments: Comment[] = [];
  telemetry: TelemetryEvent[] = [];

  addEdit(kind: EditKind, anchor: Span, before: string, after: string, at: string): void {
    this.edits.push({ kind, anchor, before, after, at });
  }

  addComment(anchor: Span, text: string, at: string): void {
    this.comments.push({ anchor, text, at });
  }

  async logTelemetry(kind: TelemetryKind, payload: string, at: string): Promise<void> {
    this.telemetry.push({ kind, at, payload_hash: await sha256Hex(payload) });
  }

  build(id: string, tenantId: string, assessmentId: string, submittedAt: string): Submission {
    return {
      type: "Submission",
      id,
      tenant_id: tenantId,
      assessment_id: assessmentId,
      submitted_at: submittedAt,
      edits: this.edits,
      comments: this.comments,
      telemetry: this.telemetry,
    };
  }
}

export async function sha256Hex(text: string): Promise<string> {
  const data = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}
