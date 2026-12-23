import { useCallback, useEffect, useState } from "react";
import { api, Summary, Team, useCredential } from "./api/client";
import { ActionConsole } from "./components/ActionConsole";
import { ModuleCard } from "./components/ModuleCard";
import { StatCard } from "./components/StatCard";

const modules = [
  ["Test Impact", "Maps changed code to components and the minimum relevant regression scope.", "POST /impact/analyze", "deterministic"],
  ["Test Data", "Reserves disposable users and creates test orders with TTL-ready persistence.", "POST /data/*", "stateful"],
  ["Environment", "Validates database, application, and configured dependency endpoints before execution.", "POST /env/check", "live"],
  ["Test Runner", "Dispatches impact-selected Playwright, pytest and JUnit checks across parallel workers.", "POST /runs/*", "pluggable"],
  ["Failure Analyzer", "Classifies failures using evidence-first rules with optional LLM enrichment and owner routing.", "POST /failures/analyze/{run}", "AI optional"],
  ["Quality Portal", "Aggregates run health, failures, readiness activity, and recent execution history.", "GET /reports/summary", "portal"],
];

export default function App() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [teams, setTeams] = useState<Team[]>([]);
  const [error, setError] = useState("");

  const refresh = useCallback(() => {
    Promise.all([api<Summary>("/reports/summary"), api<Team[]>("/teams")])
      .then(([runs, owners]) => { setSummary(runs); setTeams(owners); setError(""); })
      .catch((e) => { setTeams([]); setSummary(null); setError(e.message); });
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

      <form className="access" onSubmit={event => {
        event.preventDefault();
        useCredential(String(new FormData(event.currentTarget).get("token") || ""));
        event.currentTarget.reset();
        refresh();
      }}>
        <label>Session access <input type="password" name="token" placeholder="Live API token" autoComplete="off" /></label>
        <button>Connect</button>
        <button type="button" onClick={() => { useCredential(""); window.location.reload(); }}>Clear session</button>
      </form>
      <section className="stats-grid">
        <StatCard label="Runs" value={summary?.runs.total ?? "—"} hint="Persisted executions" />
        <StatCard label="Pass" value={summary?.runs.passed ?? "—"} hint="Completed successfully" />
        <StatCard label="Fail" value={summary?.runs.failed ?? "—"} hint="Needs investigation" />
        <StatCard label="Failures" value={summary?.failures ?? "—"} hint="Evidence records" />
      </section>

      {error && <div className="error">Access or connection error: {error}</div>}

      <section className="section-heading">
        <div><span className="eyebrow">Platform services</span><h2>Composable quality control plane</h2></div>
        <p>Start as a modular monolith; split modules only when scale or ownership requires it.</p>
      </section>
      <section className="module-grid">
        {modules.map(([title, description, endpoint, state]) => (
          <ModuleCard key={title} title={title} description={description} endpoint={endpoint} state={state} />
        ))}
      </section>

      <section className="runs-panel">
        <div className="section-heading compact"><div><span className="eyebrow">Live results · last 100 runs</span><h2>Team ownership</h2></div></div>
        <div className="table-wrap"><table>
          <thead><tr>{["Team","Owned checks","Passed","Blocked","Quarantine","CPU s","Worker s","Est. USD"].map(label => <th key={label}>{label}</th>)}</tr></thead>
          <tbody>{teams.map(t => <tr key={t.owner}><td><strong>{t.owner}</strong></td>
            <td>{t.tests.join(", ")}</td><td>{t.passed}</td><td>{t.blocked}</td>
            <td>{t.quarantine.join(", ") || "—"}</td><td>{t.cpu.toFixed(2)}</td>
            <td>{t.workerSeconds.toFixed(2)}</td><td>{t.usd.toFixed(6)}</td></tr>)}</tbody>
        </table></div>
      </section>
      <ActionConsole onComplete={refresh} />

      <section className="runs-panel">
        <div className="section-heading compact"><div><span className="eyebrow">Recent activity</span><h2>Quality runs</h2></div></div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Run</th><th>Repository</th><th>Type</th><th>Environment</th><th>Status</th><th>Selected</th><th>Gate</th></tr></thead>
            <tbody>
              {(summary?.latestRuns || []).map((run) => (
                <tr key={run.id}>
                  <td><code>{run.id.slice(0, 8)}</code></td><td>{run.repository}</td><td>{run.type}</td><td>{run.environment}</td>
                  <td><span className={`status ${run.status.toLowerCase()}`}>{run.status}</span></td>
                  <td>{String(run.summary.selected ?? "—")}</td><td>{String(run.summary.gate ?? "—")}</td>
                </tr>
              ))}
              {!summary?.latestRuns.length && <tr><td colSpan={7} className="empty">No runs yet. Use the CLI or API to execute changed tests.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
