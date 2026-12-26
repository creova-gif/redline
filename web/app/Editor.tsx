"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import proposalJson from "@/public/proposal.fixture.json";
import { OpsAccumulator, selectionOffsets } from "@/lib/submission";
import type { FlawedProposal, Span, Submission } from "@/lib/schema";

const proposal = proposalJson as FlawedProposal;

type Report = { id: string; scores: { dimension: string; score: number }[] };

function now(): string {
  return new Date().toISOString();
}

export default function Editor() {
  const docRef = useRef<HTMLDivElement>(null);
  const opsRef = useRef(new OpsAccumulator());
  const [pending, setPending] = useState<Span | null>(null);
  const [commentText, setCommentText] = useState("");
  const [replaceText, setReplaceText] = useState("");
  const [aiPayload, setAiPayload] = useState("");
  const [opCount, setOpCount] = useState(0);
  const [out, setOut] = useState<Submission | null>(null);
  const [ids, setIds] = useState({ tenant: "demo-tenant", assessment: "" });
  const [report, setReport] = useState<Report | null>(null);
  const [submitErr, setSubmitErr] = useState("");
  const [proofPath, setProofPath] = useState("");

  useEffect(() => {
    fetch("/api/assessments")
      .then((r) => (r.ok ? r.json() : { assessments: [] }))
      .then((d: { assessments: { id: string; tenant_id: string; status: string }[] }) => {
        const open = d.assessments.find((a) => a.status === "assigned");
        if (open) setIds({ tenant: open.tenant_id, assessment: open.id });
      })
      .catch(() => undefined);
  }, []);

  const bump = () => setOpCount((n) => n + 1);

  const captureSelection = useCallback(() => {
    if (!docRef.current) return;
    const span = selectionOffsets(docRef.current);
    setPending(span);
  }, []);

  const addComment = () => {
    if (!pending || !commentText.trim()) return;
    opsRef.current.addComment(pending, commentText.trim(), now());
    setCommentText("");
    bump();
  };

  const proposeReplace = () => {
    if (!pending || !replaceText.trim()) return;
    const before = proposal.body.slice(pending.start, pending.end);
    opsRef.current.addEdit("replace", pending, before, replaceText.trim(), now());
    setReplaceText("");
    bump();
  };

  const deleteSelection = () => {
    if (!pending) return;
    const before = proposal.body.slice(pending.start, pending.end);
    opsRef.current.addEdit("delete", pending, before, "", now());
    bump();
  };

  const logAi = async (kind: "ai_prompt" | "ai_paste") => {
    if (!aiPayload.trim()) return;
    await opsRef.current.logTelemetry(kind, aiPayload.trim(), now());
    setAiPayload("");
    bump();
  };

  const buildDoc = () =>
    opsRef.current.build(crypto.randomUUID(), ids.tenant, ids.assessment, now());

  const submit = () => {
    setOut(buildDoc());
  };

  const shareReport = async () => {
    if (!report) return;
    setSubmitErr("");
    setProofPath("");
    const res = await fetch("/api/share", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ report_id: report.id }),
    });
    const payload = await res.json();
    if (!res.ok) {
      setSubmitErr(payload.error ?? `share error ${res.status}`);
      return;
    }
    setProofPath(payload.path);
  };

  const submitToEngine = async () => {
    setSubmitErr("");
    setReport(null);
    setProofPath("");
    const res = await fetch("/api/submissions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(buildDoc()),
    });
    const payload = await res.json();
    if (!res.ok) {
      setSubmitErr(payload.error ?? `engine error ${res.status}`);
      return;
    }
    setReport(payload as Report);
  };

  const ops = opsRef.current;

  return (
    <section>
      <div
        ref={docRef}
        className="doc"
        onMouseUp={captureSelection}
        data-testid="proposal-body"
      >
        {proposal.body}
      </div>
      <p className="flaw-hint">
        {pending
          ? `selected [${pending.start}, ${pending.end}): “${proposal.body.slice(
              pending.start,
              pending.end,
            )}”`
          : "select a span of the proposal to act on it"}
      </p>

      <div className="toolbar">
        <input
          placeholder="comment on selection…"
          value={commentText}
          onChange={(e) => setCommentText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && addComment()}
        />
        <input
          placeholder="replacement text…"
          value={replaceText}
          onChange={(e) => setReplaceText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && proposeReplace()}
        />
      </div>
      <div className="toolbar">
        <button onClick={addComment} disabled={!pending || !commentText.trim()}>
          Comment
        </button>
        <button onClick={proposeReplace} disabled={!pending || !replaceText.trim()}>
          Propose replace
        </button>
        <button onClick={deleteSelection} disabled={!pending}>
          Propose delete
        </button>
      </div>

      <div className="ai-box">
        <textarea
          rows={2}
          placeholder="paste what you asked / got from AI (hashed, never stored raw)"
          value={aiPayload}
          onChange={(e) => setAiPayload(e.target.value)}
        />
      </div>
      <div className="toolbar">
        <button onClick={() => logAi("ai_prompt")} disabled={!aiPayload.trim()}>
          Log AI prompt
        </button>
        <button onClick={() => logAi("ai_paste")} disabled={!aiPayload.trim()}>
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
            <span className="tag">comment</span>[{c.anchor.start}–{c.anchor.end}]{" "}
            {c.text}
          </div>
        ))}
        {ops.edits.map((e, i) => (
          <div className="op" key={`e${i}`}>
            <span className="tag">{e.kind}</span>[{e.anchor.start}–{e.anchor.end}]{" "}
            “{e.before}” → “{e.after}”
          </div>
        ))}
        {ops.telemetry.map((t, i) => (
          <div className="op" key={`t${i}`}>
            <span className="tag">{t.kind}</span>
            {t.at} · hash {t.payload_hash.slice(0, 12)}…
          </div>
        ))}
      </div>

      <p className="flaw-hint">
        assessment: {ids.assessment || "none — assign one via the API"} · tenant:{" "}
        {ids.tenant}
      </p>
      <div className="toolbar" style={{ marginTop: "1.5rem" }}>
        <button className="primary" onClick={submit} disabled={opCount === 0}>
          Finish & emit submission
        </button>
        <button
          className="primary"
          onClick={submitToEngine}
          disabled={opCount === 0 || !ids.assessment}
        >
          Submit to engine
        </button>
        {report && (
          <button onClick={shareReport}>Get proof-of-work link</button>
        )}
        {out && (
          <button
            onClick={() => {
              const blob = new Blob([JSON.stringify(out, null, 2)], {
                type: "application/json",
              });
              const a = document.createElement("a");
              a.href = URL.createObjectURL(blob);
              a.download = "submission.json";
              a.click();
            }}
          >
            Download JSON
          </button>
        )}
      </div>
      {out && <pre className="out">{JSON.stringify(out, null, 2)}</pre>}
      {submitErr && <p className="flaw-hint">engine: {submitErr}</p>}
      {report && <pre className="out">{JSON.stringify(report, null, 2)}</pre>}
      {proofPath && (
        <p className="flaw-hint">
          public proof-of-work: <a href={proofPath}>{proofPath}</a>
        </p>
      )}
    </section>
  );
}
