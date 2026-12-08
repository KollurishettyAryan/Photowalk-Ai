import type { HostStats as Stats } from "@/lib/api";

export function HostStats({ stats }: { stats: Stats }) {
  const score = stats.attendance_score;
  const items = [
    { label: "Walks hosted", value: String(stats.walks_hosted), hint: "completed" },
    { label: "Walks joined", value: String(stats.walks_joined), hint: "as a participant" },
    { label: "Attendance", value: score === null ? "–" : `${score.toFixed(1)}/5`, hint: score === null ? "no completed walks yet" : "how full their walks were" },
    { label: "Total attendees", value: String(stats.total_attendees), hint: "across past walks" },
  ];
  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {items.map((item) => (
        <div key={item.label} className="rounded-xl border border-white/10 bg-black/20 p-3">
          <dt className="text-xs text-zinc-400">{item.label}</dt>
          <dd className="mt-1 text-xl font-semibold text-zinc-100">{item.value}</dd>
          <dd className="text-[11px] text-zinc-500">{item.hint}</dd>
        </div>
      ))}
    </dl>
  );
}
