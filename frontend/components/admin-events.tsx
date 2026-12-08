"use client";

import { useCallback, useEffect, useState } from "react";
import { CalendarDays, Check, MapPin, Users, X } from "lucide-react";
import { api, type AdminEvent, type AdminEvents, type HostDetails } from "@/lib/api";
import { PhotoFrame } from "@/components/photo-frame";
import { eventPhoto } from "@/lib/photos";

const tabs = [
  { value: "pending_approval", label: "Awaiting review" },
  { value: "published", label: "Published" },
  { value: "rejected", label: "Denied" },
  { value: "", label: "All walks" },
];

const statusStyle: Record<string, string> = {
  pending_approval: "bg-yellow-500/15 text-yellow-300",
  published: "bg-emerald-500/15 text-emerald-300",
  rejected: "bg-red-500/15 text-red-300",
  cancelled: "bg-zinc-500/15 text-zinc-400",
};
const statusLabel: Record<string, string> = { pending_approval: "Awaiting review", published: "Published", rejected: "Denied", cancelled: "Cancelled" };

// Admin review queue: every walk a host submits stays private until it is approved here.
export function AdminEvents() {
  const [tab, setTab] = useState("pending_approval");
  const [data, setData] = useState<AdminEvents | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api.adminEvents(tab).then(setData).catch(() => setError("Could not load walks."));
  }, [tab]);
  useEffect(load, [load]);

  const total = data ? Object.values(data.counts).reduce((a, b) => a + b, 0) : 0;
  const count = (status: string) => (status ? data?.counts[status] ?? 0 : total);

  return (
    <section className="mt-8">
      <h2 className="text-lg font-semibold">Walk approvals</h2>
      <p className="mt-1 text-sm text-zinc-400">New walks stay hidden from members until you approve them. You can also deny a published walk; doing so cancels its confirmed and waitlisted bookings. The host sees your reason.</p>
      <div className="mt-4 flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button key={t.label} onClick={() => setTab(t.value)}
            className={`rounded-full border px-4 py-2 text-sm transition ${tab === t.value ? "border-orange-400 text-orange-300" : "border-white/15 text-zinc-300 hover:border-white/40"}`}>
            {t.label} <span className="ml-1 text-xs text-zinc-500">{data ? count(t.value) : ""}</span>
          </button>
        ))}
      </div>
      {error && <p className="mt-3 text-sm text-red-400">{error}</p>}
      {!data ? (
        <p className="mt-4 text-sm text-zinc-500">Loading walks…</p>
      ) : data.events.length === 0 ? (
        <div className="mt-4 rounded-2xl border border-white/10 bg-white/[0.03] p-8 text-center text-sm text-zinc-400">
          {tab === "pending_approval" ? "Nothing to review. New walks from hosts will appear here." : "No walks here."}
        </div>
      ) : (
        <div className="mt-4 space-y-3">
          {data.events.map((e) => <ReviewCard key={e.id} event={e} onDone={load} />)}
        </div>
      )}
    </section>
  );
}

function HostPanel({ host: h }: { host: HostDetails }) {
  const rows: [string, React.ReactNode][] = [
    ["Name", h.name],
    ["Email", <a key="e" href={`mailto:${h.email}`} className="text-orange-300 hover:underline">{h.email}</a>],
    ["Phone", h.phone || <span key="p" className="text-zinc-500">Not given yet</span>],
    ["City", h.city || <span key="c" className="text-zinc-500">Not set</span>],
    ["Member since", new Date(h.member_since).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })],
    ["Experience", [h.experience, h.camera].filter(Boolean).join(" · ") || <span key="x" className="text-zinc-500">Onboarding not completed</span>],
    ["Track record", `${h.stats.walks_hosted} walks hosted${h.stats.attendance_score !== null ? `, attendance ${h.stats.attendance_score}/5` : ""} · ${h.walks_approved} approved · ${h.walks_denied} denied`],
  ];
  return (
    <div className="mt-3 rounded-xl border border-white/10 bg-black/20 p-3">
      <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">Host details</p>
      <dl className="mt-2 grid gap-x-4 gap-y-1 text-xs sm:grid-cols-[110px_1fr]">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-zinc-500">{k}</dt>
            <dd className="text-zinc-200">{v}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function ReviewCard({ event: e, onDone }: { event: AdminEvent; onDone: () => void }) {
  const [denying, setDenying] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const past = e.date < new Date().toISOString().slice(0, 10);

  const act = async (run: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await run();
      setDenying(false);
      setReason("");
      setBusy(false);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setBusy(false);
    }
  };

  return (
    <article className="flex flex-col gap-4 rounded-2xl border border-white/10 bg-white/[0.03] p-4 sm:flex-row">
      <PhotoFrame src={eventPhoto(e)} alt={e.title} className="h-32 shrink-0 rounded-xl sm:w-48" shade={false} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`rounded-full px-2.5 py-0.5 text-xs ${statusStyle[e.status] ?? ""}`}>{statusLabel[e.status] ?? e.status}</span>
          {past && <span className="rounded-full bg-zinc-500/15 px-2.5 py-0.5 text-xs text-zinc-400">Date passed</span>}
        </div>
        <h3 className="mt-2 font-semibold">
          {e.status === "published" || e.status === "pending_approval" || e.status === "rejected" ? <a href={`/events/${e.id}`} className="hover:text-orange-300">{e.title}</a> : e.title}
        </h3>
        <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-400">
          <span className="flex items-center gap-1"><MapPin size={12} />{e.location}, {e.city}</span>
          <span className="flex items-center gap-1"><CalendarDays size={12} />{e.date}, {e.start_time}–{e.end_time}</span>
          <span className="flex items-center gap-1"><Users size={12} />{e.capacity - e.spots_left}/{e.capacity} booked</span>
          <span>{e.fee ? `₹${e.fee}` : "Free"} · {e.style} · {e.level}</span>
        </p>
        <p className="mt-1 text-xs text-zinc-400">
          Hosted by {e.organizer_id ? <a href={`/hosts/${e.organizer_id}`} className="text-orange-300 hover:underline">{e.organizer}</a> : e.organizer}
        </p>
        <p className="mt-3 text-xs font-medium uppercase tracking-wide text-zinc-500">Purpose of the walk</p>
        <p className={`mt-1 text-sm text-zinc-300 ${e.status === "pending_approval" ? "" : "line-clamp-2"}`}>{e.description}</p>
        {e.equipment && <p className="mt-1 text-xs text-zinc-400">Bring: {e.equipment}</p>}
        {e.host && e.status === "pending_approval" && <HostPanel host={e.host} />}
        {e.review_note && <p className="mt-2 text-xs text-red-300">Denied: {e.review_note}</p>}
        {error && <p role="alert" className="mt-2 text-xs text-red-400">{error}</p>}

        {(e.status === "pending_approval" || e.status === "published") && !denying && (
          <div className="mt-3 flex flex-wrap gap-2">
            {e.status === "pending_approval" && (
              <button disabled={busy || past} onClick={() => act(() => api.approveEvent(e.id))}
                title={past ? "This walk's date has passed" : undefined}
                className="flex items-center gap-1.5 rounded-full bg-emerald-500 px-4 py-1.5 text-sm font-semibold text-black transition hover:bg-emerald-400 disabled:opacity-50">
                <Check size={15} /> Approve
              </button>
            )}
            <button disabled={busy} onClick={() => setDenying(true)}
              className="flex items-center gap-1.5 rounded-full border border-red-400/50 px-4 py-1.5 text-sm text-red-300 transition hover:bg-red-500/10 disabled:opacity-50">
              <X size={15} /> {e.status === "published" ? "Deny published walk" : "Deny"}
            </button>
          </div>
        )}
        {denying && (
          <form className="mt-3 space-y-2" onSubmit={(ev) => { ev.preventDefault(); act(() => api.denyEvent(e.id, reason.trim())); }}>
            <label className="block text-xs text-zinc-400" htmlFor={`reason-${e.id}`}>
              {e.status === "published"
                ? "Reason for withdrawing this published walk (required; shown to the host). Confirmed and waitlisted bookings will be cancelled."
                : "Reason for the host (required, shown to them)"}
            </label>
            <textarea id={`reason-${e.id}`} value={reason} onChange={(ev) => setReason(ev.target.value)} rows={2} maxLength={500}
              placeholder="e.g. Please add the exact meeting point."
              className="w-full rounded-xl border border-white/15 bg-white/[0.05] px-3 py-2 text-sm outline-none focus:border-orange-400" />
            <div className="flex gap-2">
              <button type="submit" disabled={busy || reason.trim().length < 5}
                className="rounded-full bg-red-500 px-4 py-1.5 text-sm font-semibold text-white transition hover:bg-red-400 disabled:opacity-50">
                {e.status === "published" ? "Deny walk and cancel bookings" : "Deny walk"}
              </button>
              <button type="button" onClick={() => { setDenying(false); setReason(""); }} className="rounded-full border border-white/15 px-4 py-1.5 text-sm">Cancel</button>
            </div>
          </form>
        )}
      </div>
    </article>
  );
}
