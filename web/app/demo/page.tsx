import Editor from "../Editor";

export default function DemoPage() {
  return (
    <main>
      <h1>REDLINE — Work Sample (demo)</h1>
      <p className="meta">
        Review the proposal below. Select text to comment or propose a
        fix. What you question, fix, and delegate is what gets scored.
        Running on the bundled fixture — real invites live at /a/…
      </p>
      <Editor />
    </main>
  );
}
