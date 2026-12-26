import Editor from "./Editor";

export default function Page() {
  return (
    <main>
      <h1>REDLINE — Work Sample</h1>
      <p className="meta">
        Review the proposal below. Select text to comment or propose a fix.
        What you question, fix, and delegate is what gets scored.
      </p>
      <Editor />
    </main>
  );
}
