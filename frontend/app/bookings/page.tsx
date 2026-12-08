"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, Calendar, Camera, MapPin } from "lucide-react";
import { useSession } from "@/hooks/use-session";
import { api, type Booking } from "@/lib/api";
import { PhotoFrame } from "@/components/photo-frame";
import { eventPhoto } from "@/lib/photos";

const statusLabel = { confirmed: "Confirmed", waitlisted: "Waitlisted", cancelled: "Cancelled" } as const;
const paymentLabel = { not_required: "Free", demo_pending: "Demo payment pending", demo_paid: "Demo paid" } as const;

export default function BookingsPage() {
  const session = useSession();
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"upcoming" | "past">("upcoming");

  useEffect(() => {
    if (session.loading) return;
    api
      .listBookings()
      .then((r) => setBookings(r.bookings))
      .catch((e: Error) => setError(e.message));
  }, [session.loading]);

  if (session.loading) return <main className="min-h-screen bg-[#0b0b0d]" />;

  const shown = (bookings ?? []).filter((b) => b.past === (tab === "past"));

  const cancel = async (id: number) => {
    setError("");
    try {
      const updated = await api.cancelBooking(id);
      setBookings((list) => (list ?? []).map((b) => (b.id === id ? updated : b)));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not cancel the booking");
    }
  };

  return (
    <main className="min-h-screen bg-[#0b0b0d] text-zinc-100">
      <nav className="border-b border-white/10">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 lg:px-10">
          <a href="/" className="flex items-center gap-2 font-semibold">
            <Camera size={20} className="text-orange-400" /> PhotoWalk
            <span className="rounded bg-orange-500 px-1.5 text-xs font-bold text-black">AI</span>
          </a>
          <a href="/dashboard" className="text-sm text-zinc-400 transition hover:text-white">Dashboard</a>
        </div>
      </nav>

      <div className="mx-auto max-w-3xl px-6 py-10">
        <a href="/dashboard" className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><ArrowLeft size={15} /> Back to dashboard</a>
        <h1 className="mt-6 text-3xl font-semibold">My bookings</h1>
        <p className="mt-2 text-sm text-zinc-400">Payments are simulated; no real money is taken.</p>

        <div className="mt-6 flex gap-2" role="tablist">
          {(["upcoming", "past"] as const).map((t) => (
            <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className={`rounded-full px-5 py-2 text-sm capitalize transition ${tab === t ? "bg-orange-500 font-semibold text-black" : "border border-white/15 text-zinc-300 hover:border-orange-400"}`}>{t}</button>
          ))}
        </div>

        {error && <p role="alert" className="mt-4 text-sm text-red-400">{error}</p>}

        <div className="mt-6 space-y-4">
          {bookings === null && !error ? (
            <p className="text-sm text-zinc-500">Loading…</p>
          ) : shown.length === 0 ? (
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-10 text-center">
              <p className="font-medium">Nothing here yet</p>
              <a href="/explore" className="mt-4 inline-block rounded-full bg-orange-500 px-5 py-2 text-sm font-semibold text-black">Find a walk</a>
            </div>
          ) : (
            shown.map((b, i) => (
              <article key={b.id} className="flex flex-col overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03] sm:flex-row">
                <PhotoFrame src={eventPhoto(b.event)} alt={`${b.event.title}, ${b.event.city}`} className="h-28 sm:h-auto sm:w-40" sizes="(min-width: 640px) 160px, 100vw" shade={false} priority={i < 2} />
                <div className="flex-1 space-y-2 p-5">
                  <div className="flex items-start justify-between gap-3">
                    <h2 className="font-semibold">{b.event.title}</h2>
                    <span className={`rounded-full px-3 py-1 text-xs ${b.status === "cancelled" ? "bg-red-500/15 text-red-300" : "bg-orange-500/15 text-orange-300"}`}>{statusLabel[b.status]}</span>
                  </div>
                  <p className="flex items-center gap-1.5 text-xs text-zinc-400"><Calendar size={13} />{new Date(b.event.date).toLocaleDateString("en-IN", { day: "numeric", month: "short" })} · {b.event.start_time}</p>
                  <p className="flex items-center gap-1.5 text-xs text-zinc-400"><MapPin size={13} />{b.event.location}, {b.event.city}</p>
                  {b.status !== "cancelled" && <p className="text-xs text-zinc-500">{paymentLabel[b.payment_status]}{b.event.is_sample ? " · sample event" : ""}</p>}
                  <div className="flex gap-3 pt-2 text-xs">
                    <a href={`/events/${b.event.id}`} className="rounded-full border border-white/15 px-4 py-1.5 transition hover:border-orange-400">View walk</a>
                    {!b.past && b.status !== "cancelled" && (
                      <button onClick={() => cancel(b.id)} className="rounded-full border border-red-400/30 px-4 py-1.5 text-red-300 transition hover:bg-red-500/10">Cancel booking</button>
                    )}
                  </div>
                </div>
              </article>
            ))
          )}
        </div>
      </div>
    </main>
  );
}
