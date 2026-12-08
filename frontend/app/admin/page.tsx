"use client";

import { useEffect, useState } from "react";
import { Camera, Gauge, Info, ShieldAlert } from "lucide-react";
import { useSession } from "@/hooks/use-session";
import { api, type AdminLogs, type EvalReport } from "@/lib/api";
import { AdminEvents } from "@/components/admin-events";

type Metric = { label: string; keys: string[]; invert?: boolean };

const metricDefs: Metric[] = [
  { label: "Task completion rate", keys: ["task_completion"] },
  { label: "Agent routing accuracy", keys: ["routing_accuracy"] },
  { label: "Tool execution success", keys: ["tool_success"] },
  { label: "Booking validation accuracy", keys: ["booking_validation"] },
  { label: "Guardrail violation rate", keys: ["guardrail_compliance"], invert: true },
  { label: "Recommendation relevance", keys: ["recommendation_relevance"] },
];

const knownAgents = ["Master Orchestrator", "Orchestrator", "Discovery Agent", "Event Planner Agent", "Photography Expert", "Registration Agent", "Trust & Safety Agent"];

export default function AdminPage() {
  const session = useSession();
  const [logs, setLogs] = useState<AdminLogs | null>(null);
  const [evals, setEvals] = useState<EvalReport | null>(null);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");

  const isAdmin = session.user?.role === "admin";

  useEffect(() => {
    if (session.loading || !isAdmin) return;
    api.adminEvaluations().then(setEvals).catch(() => setError("Could not load evaluation results."));
  }, [session.loading, isAdmin]);

  useEffect(() => {
    if (session.loading || !isAdmin) return;
    api.adminLogs(filter || undefined).then(setLogs).catch(() => setError("Could not load execution history."));
  }, [session.loading, isAdmin, filter]);

  if (session.loading) return <main className="min-h-screen bg-[#0b0b0d]" />;
  if (!isAdmin)
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#0b0b0d] px-6 text-center text-zinc-100">
        <div>
          <ShieldAlert size={36} className="mx-auto text-orange-400" />
          <h1 className="mt-4 text-2xl font-semibold">Admin only</h1>
          <p className="mt-2 text-sm text-zinc-400">This area is for the PhotoWalk admin. Log in with the admin account to review walks.</p>
          <a href="/dashboard" className="mt-6 inline-block rounded-full bg-orange-500 px-5 py-2 text-sm font-semibold text-black">Back to dashboard</a>
        </div>
      </main>
    );

  const report = evals && evals.available ? evals : null;
  const stats = (def: Metric) => {
    if (!report) return null;
    const parts = def.keys.map((k) => report.metrics[k]).filter(Boolean);
    const total = parts.reduce((n, p) => n + p.total, 0);
    if (!total) return null;
    const passed = parts.reduce((n, p) => n + p.passed, 0);
    return { passed, total };
  };
  const agentNames = Array.from(new Set([...knownAgents.filter((a) => logs?.agents.some((x) => x.agent === a)), ...(logs?.agents.map((a) => a.agent) ?? [])]));

  return (
    <main className="min-h-screen bg-[#0b0b0d] text-zinc-100">
      <nav className="border-b border-white/10">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 lg:px-10">
          <a href="/" className="flex items-center gap-2 font-semibold">
            <Camera size={20} className="text-orange-400" /> PhotoWalk
            <span className="rounded bg-orange-500 px-1.5 text-xs font-bold text-black">AI</span>
          </a>
          <div className="flex items-center gap-4 text-sm">
            <a href="/explore" className="text-zinc-400 transition hover:text-white">Browse walks</a>
            <button onClick={session.logout} className="rounded-full border border-white/15 px-4 py-2 text-xs text-zinc-300 transition hover:border-orange-400">Log out</button>
          </div>
        </div>
      </nav>

      <div className="mx-auto max-w-6xl px-6 py-10 lg:px-10">
        <p className="text-sm text-orange-400">Admin</p>
        <h1 className="mt-1 text-3xl font-semibold">PhotoWalk admin</h1>
        <p className="mt-2 text-sm text-zinc-400">Signed in as {session.user?.email}. Review walks submitted by hosts, and check how the AI agents are performing.</p>

        <AdminEvents />

        <h2 className="mt-12 text-2xl font-semibold">Agent evaluation</h2>
        <p className="mt-2 flex items-start gap-2 text-sm text-zinc-400">
          <Info size={16} className="mt-0.5 shrink-0 text-orange-400" />
          {report
            ? `Scores come from the last recorded pytest run (${new Date(report.generated_at).toLocaleString()}): ${report.passed} of ${report.total} scenarios passed. LLM ${report.llm}. Synthetic data only.`
            : "No evaluation run is recorded yet, so no scores are shown. Run `python -m pytest evaluations` in backend/ to record one."}
        </p>
        {error && <p className="mt-3 text-sm text-red-400">{error}</p>}

        <section className="mt-8">
          <h2 className="text-lg font-semibold">Evaluation metrics</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {metricDefs.map((def) => {
              const s = stats(def);
              const pct = s ? Math.round(((def.invert ? s.total - s.passed : s.passed) / s.total) * 100) : null;
              return (
                <div key={def.label} className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                  <p className="flex items-center gap-2 text-sm text-zinc-400"><Gauge size={15} className="text-orange-400" />{def.label}</p>
                  <p className="mt-3 text-2xl font-semibold">{pct === null ? "Not measured" : `${pct}%`}</p>
                  <p className="mt-1 text-xs text-zinc-500">
                    {s ? (def.invert ? `${s.total - s.passed} violations in ${s.total} guardrail scenarios` : `${s.passed} of ${s.total} scenarios passed`) : "Awaiting test runs"}
                  </p>
                </div>
              );
            })}
          </div>
          {report && report.scenarios.some((s) => !s.passed) && (
            <div className="mt-4 rounded-2xl border border-red-500/30 bg-red-500/5 p-4 text-sm">
              <p className="font-medium text-red-300">Failing scenarios</p>
              <ul className="mt-2 space-y-1 text-zinc-300">
                {report.scenarios.filter((s) => !s.passed).map((s) => <li key={s.id}>{s.agent}: {s.description} <span className="text-zinc-500">({s.detail})</span></li>)}
              </ul>
            </div>
          )}
        </section>

        <section className="mt-10">
          <h2 className="text-lg font-semibold">Agents</h2>
          {agentNames.length === 0 ? (
            <p className="mt-4 text-sm text-zinc-400">No agent has run yet.</p>
          ) : (
            <div className="mt-4 flex flex-wrap gap-2">
              {agentNames.map((name) => {
                const a = logs?.agents.find((x) => x.agent === name);
                if (!a) return null;
                return (
                  <button key={name} onClick={() => setFilter(filter === name ? "" : name)}
                    className={`rounded-full border px-4 py-2 text-sm transition ${filter === name ? "border-orange-400 text-orange-300" : "border-white/15 text-zinc-300 hover:border-white/40"}`}>
                    {name} <span className="ml-1 text-xs text-zinc-500">{a.success}/{a.runs} ok</span>
                  </button>
                );
              })}
            </div>
          )}
        </section>

        <section className="mt-10">
          <h2 className="text-lg font-semibold">Execution history{filter ? `: ${filter}` : ""}</h2>
          {!logs || logs.runs.length === 0 ? (
            <div className="mt-4 rounded-2xl border border-white/10 bg-white/[0.03] p-10 text-center">
              <p className="font-medium">No agent runs recorded</p>
              <p className="mt-1 text-sm text-zinc-400">Use the Assistant, Explore or Create Event pages and runs will appear here.</p>
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-2xl border border-white/10">
              <table className="w-full text-left text-sm">
                <thead className="bg-white/[0.04] text-xs uppercase text-zinc-400">
                  <tr>{["Time", "Agent", "Task", "Input", "Output", "Status"].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr>
                </thead>
                <tbody>
                  {logs.runs.map((r) => (
                    <tr key={r.id} className="border-t border-white/10 align-top">
                      <td className="whitespace-nowrap px-4 py-3 text-zinc-500">{new Date(r.created_at.replace(" ", "T") + "Z").toLocaleString()}</td>
                      <td className="px-4 py-3">{r.agent}</td>
                      <td className="px-4 py-3 text-zinc-400">{r.task}</td>
                      <td className="px-4 py-3 text-zinc-400">{r.input}</td>
                      <td className="px-4 py-3 text-zinc-400">{r.output}</td>
                      <td className={`px-4 py-3 ${r.status === "error" ? "text-red-400" : "text-emerald-400"}`}>{r.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
