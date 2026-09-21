import { useCallback, useEffect, useState } from "react";
import { api, Summary } from "./api/client";
import { ActionConsole } from "./components/ActionConsole";
import { ModuleCard } from "./components/ModuleCard";
import { StatCard } from "./components/StatCard";

const modules = [
  ["Test Impact", "Maps changed code to components and the minimum relevant regression scope.", "POST /impact/analyze", "deterministic"],
  ["Test Data", "Reserves disposable users and creates test orders with TTL-ready persistence.", "POST /data/*", "stateful"],
  ["Environment", "Validates database, application, and configured dependency endpoints before execution.", "POST /env/check", "live"],
  ["Test Runner", "Creates changed-test and reproduction runs; adapter boundary supports Playwright/JUnit/GitHub Actions later.", "POST /runs/*", "pluggable"],
  ["Failure Analyzer", "Classifies failures using evidence-first rules with optional LLM enrichment and owner routing.", "POST /failures/analyze/{run}", "AI optional"],
  ["Quality Portal", "Aggregates run health, failures, readiness activity, and recent execution history.", "GET /reports/summary", "portal"],
];

export default function App() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState("");

  const refresh = useCallback(() => {
    api<Summary>("/reports/summary").then(setSummary).catch((e) => setError(e.message));
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  return (
    <main>
      <header className="hero">
        <div>
          <span className="eyebrow">Developer Quality Platform</span>
          <h1>Quality signals where developers work.</h1>
          <p>One CLI and one portal for impact analysis, test data, environment readiness, execution, failure intelligence, and reporting.</p>
        </div>
        <div className="hero-code"><span>$</span> qa test changed</div>
      </header>

      <section className="stats-grid">
        <StatCard label="Runs" value={summary?.runs.total ?? "—"} hint="Persisted executions" />
        <StatCard label="Pass" value={summary?.runs.passed ?? "—"} hint="Completed successfully" />
        <StatCard label="Fail" value={summary?.runs.failed ?? "—"} hint="Needs investigation" />
        <StatCard label="Failures" value={summary?.failures ?? "—"} hint="Evidence records" />
      </section>

      {error && <div className="error">Backend unavailable: {error}</div>}

      <section className="section-heading">
        <div><span className="eyebrow">Platform services</span><h2>Composable quality control plane</h2></div>
        <p>Start as a modular monolith; split modules only when scale or ownership requires it.</p>
      </section>
      <section className="module-grid">
        {modules.map(([title, description, endpoint, state]) => (
          <ModuleCard key={title} title={title} description={description} endpoint={endpoint} state={state} />
        ))}
      </section>

      <ActionConsole onComplete={refresh} />

      <section className="runs-panel">
        <div className="section-heading compact"><div><span className="eyebrow">Recent activity</span><h2>Quality runs</h2></div></div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Run</th><th>Repository</th><th>Type</th><th>Environment</th><th>Status</th><th>Selected</th></tr></thead>
            <tbody>
              {(summary?.latestRuns || []).map((run) => (
                <tr key={run.id}>
                  <td><code>{run.id.slice(0, 8)}</code></td><td>{run.repository}</td><td>{run.type}</td><td>{run.environment}</td>
                  <td><span className={`status ${run.status.toLowerCase()}`}>{run.status}</span></td>
                  <td>{String(run.summary.selected ?? "—")}</td>
                </tr>
              ))}
              {!summary?.latestRuns.length && <tr><td colSpan={6} className="empty">No runs yet. Use the CLI or API to execute changed tests.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
