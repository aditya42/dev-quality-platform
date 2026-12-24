import { FormEvent, useState } from "react";
import { api } from "../api/client";

export function ActionConsole({ onComplete }: { onComplete: () => void }) {
  const [repo, setRepo] = useState("checkout");
  const [env, setEnv] = useState("qa");
  const [files, setFiles] = useState("services/checkout/checkout_service.py\nservices/payment/card_service.py");
  const [output, setOutput] = useState("Run a quality check to see impact + readiness.");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const launch = (event.nativeEvent as SubmitEvent).submitter?.id === "launch";
    setBusy(true);
    try {
      const payload = await api<Record<string, unknown>>(launch ? "/runs/changed" : "/check", {
        method: "POST",
        body: JSON.stringify({
          repository: repo,
          environment: env,
          commit: "working-tree",
          changed_files: files.split("\n").map((v) => v.trim()).filter(Boolean),
        }),
      });
      setOutput(JSON.stringify(payload, null, 2));
      onComplete();
    } catch (error) {
      setOutput(error instanceof Error ? error.message : String(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="console-panel">
      <div>
        <span className="eyebrow">Developer workflow</span>
        <h2>Quality check</h2>
        <p>Equivalent to <code>qa check</code>: readiness first, then change impact and recommended coverage.</p>
      </div>
      <form onSubmit={submit} className="console-form">
        <label>Repository<input value={repo} onChange={(e) => setRepo(e.target.value)} /></label>
        <label>Environment<input value={env} onChange={(e) => setEnv(e.target.value)} /></label>
        <label className="wide">Changed files<textarea rows={4} value={files} onChange={(e) => setFiles(e.target.value)} /></label>
        <button type="submit" disabled={busy}>{busy ? "Checking…" : "Run quality check"}</button>
        <button type="submit" id="launch" disabled={busy}>Run selected tests</button>
      </form>
      <pre>{output}</pre>
    </section>
  );
}
