"use client";

import { useCallback, useRef, useState } from "react";
import { OpsAccumulator, selectionOffsets } from "@/lib/submission";
import type {
  CandidateInvite,
  Span,
  SubmissionAccepted,
} from "@/lib/schema";

function now(): string {
  return new Date().toISOString();
}

/**
 * Candidate-side editor for the invite flow (ADR-012). Same ops
 * model as the demo editor — comments, edits, hashed AI telemetry —
 * but sourced from the redacted invite doc and submitted through the
 * rlc_ token. tenant_id is sent empty; the engine injects it from
 * the token's pinned assessment.
 */
export default function InviteEditor({
  token,
  invite,
}: {
  token: string;
  invite: CandidateInvite;
}) {
  const docRef = useRef<HTMLDivElement>(null);
  const opsRef = useRef(new OpsAccumulator());
  const body = invite.proposal.body;
  const closed = invite.status !== "assigned";

  const [pending, setPending] = useState<Span | null>(null);
  const [commentText, setCommentText] = useState("");
  const [replaceText, setReplaceText] = useState("");
  const [aiPayload, setAiPayload] = useState("");
  const [opCount, setOpCount] = useState(0);
  const [accepted, setAccepted] = useState<SubmissionAccepted | null>(null);
  const [submitErr, setSubmitErr] = useState("");
  const [busy, setBusy] = useState(false);

  const bump = () => setOpCount((n) => n + 1);

  const captureSelection = useCallback(() => {
    if (!docRef.current) return;
    setPending(selectionOffsets(docRef.current));
  }, []);

  const addComment = () => {
    if (!pending || !commentText.trim()) return;
    opsRef.current.addComment(pending, commentText.trim(), now());
    setCommentText("");
    bump();
  };

  const proposeReplace = () => {
    if (!pending || !replaceText.trim()) return;
    const before = body.slice(pending.start, pending.end);
    opsRef.current.addEdit("replace", pending, before, replaceText.trim(), now());
    setReplaceText("");
    bump();
  };

  const deleteSelection = () => {
    if (!pending) return;
    const before = body.slice(pending.start, pending.end);
    opsRef.current.addEdit("delete", pending, before, "", now());
    bump();
  };

  const logAi = async (kind: "ai_prompt" | "ai_paste") => {
    if (!aiPayload.trim()) return;
    await opsRef.current.logTelemetry(kind, aiPayload.trim(), now());
    setAiPayload("");
    bump();
  };

  const submit = async () => {
    setSubmitErr("");
    setBusy(true);
    try {
      const doc = opsRef.current.build(
        crypto.randomUUID(),
        "", // tenant_id is redacted from the invite — the engine injects it
        invite.assessment_id,
        now(),
      );
      const res = await fetch(`/api/invite/${token}/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(doc),
      });
      const payload = await res.json();
      if (!res.ok) {
        setSubmitErr(payload.error ?? `submit error ${res.status}`);
        return;
      }
      setAccepted(payload as SubmissionAccepted);
    } finally {
      setBusy(false);
    }
  };

  const ops = opsRef.current;

  if (accepted) {
    return (
      <section>
        <h2>Sealed.</h2>
        <p className="meta">
          Your marks are chained into the assessment record. The hiring
          team can now see your score report; you keep this attestation
          as proof of what you submitted.
        </p>
        <pre className="out">{JSON.stringify(accepted, null, 2)}</pre>
      </section>
    );
  }

  return (
    <section>
      <div
        ref={docRef}
        className="doc"
        onMouseUp={captureSelection}
        data-testid="proposal-body"
      >
        {body}
      </div>
      <p className="flaw-hint">
        {pending
          ? `selected [${pending.start}, ${pending.end}): “${body.slice(
              pending.start,
              pending.end,
            )}”`
          : "select a span of the proposal to act on it"}
      </p>

      <div className="toolbar">
        <input
          aria-label="comment on selected text"
          placeholder="comment on selection…"
          value={commentText}
          onChange={(e) => setCommentText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && addComment()}
          disabled={closed}
        />
        <input
          aria-label="replacement text for selected span"
          placeholder="replacement text…"
          value={replaceText}
          onChange={(e) => setReplaceText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && proposeReplace()}
          disabled={closed}
        />
      </div>
      <div className="toolbar">
        <button onClick={addComment} disabled={closed || !pending || !commentText.trim()}>
          Comment
        </button>
        <button
          onClick={proposeReplace}
          disabled={closed || !pending || !replaceText.trim()}
        >
          Propose replace
        </button>
        <button onClick={deleteSelection} disabled={closed || !pending}>
          Propose delete
        </button>
      </div>

      <div className="ai-box">
        <textarea
          rows={2}
          aria-label="AI prompt or response text (hashed, never stored raw)"
          placeholder="paste what you asked / got from AI (hashed, never stored raw)"
          value={aiPayload}
          onChange={(e) => setAiPayload(e.target.value)}
          disabled={closed}
        />
      </div>
      <div className="toolbar">
        <button onClick={() => logAi("ai_prompt")} disabled={closed || !aiPayload.trim()}>
          Log AI prompt
        </button>
        <button onClick={() => logAi("ai_paste")} disabled={closed || !aiPayload.trim()}>
          Log AI paste
        </button>
      </div>

      <div className="ops">
        <h2>
          ops captured — {ops.edits.length} edits · {ops.comments.length}{" "}
          comments · {ops.telemetry.length} telemetry
        </h2>
        {ops.comments.map((c, i) => (
          <div className="op" key={`c${i}`}>
            <span className="tag">comment</span>[{c.anchor.start}–
            {c.anchor.end}] {c.text}
          </div>
        ))}
        {ops.edits.map((e, i) => (
          <div className="op" key={`e${i}`}>
            <span className="tag">{e.kind}</span>[{e.anchor.start}–
            {e.anchor.end}] “{e.before}” → “{e.after}”
          </div>
        ))}
        {ops.telemetry.map((t, i) => (
          <div className="op" key={`t${i}`}>
            <span className="tag">{t.kind}</span>
            {t.at} · hash {t.payload_hash.slice(0, 12)}…
          </div>
        ))}
      </div>

      {closed && (
        <p className="flaw-hint">
          this assessment is {invite.status} — submissions are closed
        </p>
      )}
      <div className="toolbar" style={{ marginTop: "1.5rem" }}>
        <button
          className="primary"
          onClick={submit}
          disabled={closed || busy || opCount === 0}
        >
          {busy ? "Sealing…" : "Submit marks"}
        </button>
      </div>
      {submitErr && <p className="flaw-hint">submit: {submitErr}</p>}
    </section>
  );
}
