"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { ArrowLeft, Backpack, Bot, Calendar, Camera, Clock, Hourglass, Info, MapPin, Pencil, User, Users } from "lucide-react";
import { api, ApiError, type Advice, type Booking, type EventItem, type EventMatch, type HostProfile, type RegistrationCheck } from "@/lib/api";
import { AccountNav } from "@/components/account-nav";
import { HostAvatar } from "@/components/host-avatar";
import { HostStats } from "@/components/host-stats";
import { MatchDialog } from "@/components/match-dialog";
import { PhotoFrame } from "@/components/photo-frame";
import { WhosGoing } from "@/components/whos-going";
import { useOptionalUser } from "@/hooks/use-optional-user";
import { eventPhoto } from "@/lib/photos";

export default function EventDetailsPage() {
  const { id } = useParams<{ id: string }>();
  const { user, logout } = useOptionalUser();
  const [walk, setWalk] = useState<EventItem | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "missing" | "error">("loading");
  const [booking, setBooking] = useState<Booking | null>(null);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [check, setCheck] = useState<RegistrationCheck | null>(null);
  const [host, setHost] = useState<HostProfile | null>(null);
  const loginUrl = `/login?next=${encodeURIComponent(`/events/${id}`)}`;
  const hostId = walk?.organizer_id;
  const published = walk?.status === "published";

  useEffect(() => {
    if (!hostId) return;
    api.getHost(hostId).then(setHost).catch(() => setHost(null));
  }, [hostId]);

  useEffect(() => {
    if (state !== "ready" || !user || !published) return;
    api.registrationCheck(id).then(setCheck).catch(() => setCheck(null));
  }, [state, id, booking, user, published]);

  useEffect(() => {
    if (state !== "ready" || !user || !published) return;
    api.photographyAdvice(id).then(setAdvice).catch(() => setAdvice(null));
  }, [state, id, user, published]);
  const [reserving, setReserving] = useState(false);
  const [error, setError] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [match, setMatch] = useState<EventMatch | null>(null);
  const [matchError, setMatchError] = useState("");

  const reserve = () => {
    if (!user) {
      window.location.href = loginUrl;
      return;
    }
    setError("");
    setDialogOpen(true);
    if (match) return;
    setMatchError("");
    api
      .eventMatch(id)
      .then(setMatch)
      .catch((e: unknown) => {
        if (e instanceof ApiError && e.status === 401) window.location.href = loginUrl;
        else setMatchError("The match check isn't available right now. You can still reserve your spot.");
      });
  };

  const closeDialog = useCallback(() => setDialogOpen(false), []);
  // Local calendar date, matching how walk dates are stored.
  const ended = !!walk && walk.date < new Date().toLocaleDateString("en-CA");
  const live = published;

  const confirmReservation = async (phone: string) => {
    setReserving(true);
    setError("");
    try {
      setBooking(await api.registerForEvent(id, phone));
      setDialogOpen(false);
      api.getEvent(id).then(setWalk).catch(() => undefined);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) window.location.href = loginUrl;
      else {
        setDialogOpen(false);
        setError(e instanceof Error ? e.message : "Could not reserve a spot");
      }
    } finally {
      setReserving(false);
    }
  };

  useEffect(() => {
    api
      .getEvent(id)
      .then((event) => {
        setWalk(event);
        setState("ready");
      })
      .catch((e: unknown) => setState(e instanceof ApiError && e.status === 404 ? "missing" : "error"));
  }, [id]);

  return (
    <main className="min-h-screen bg-[#0b0b0d] text-zinc-100">
      <nav className="border-b border-white/10">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 lg:px-10">
          <a href="/" className="flex items-center gap-2 font-semibold">
            <Camera size={20} className="text-orange-400" /> PhotoWalk
            <span className="rounded bg-orange-500 px-1.5 text-xs font-bold text-black">AI</span>
          </a>
          <AccountNav />
        </div>
      </nav>

      <div className="mx-auto max-w-5xl px-6 py-10 lg:px-10">
        <div className="flex flex-wrap gap-5">
          <a href="/explore" className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><ArrowLeft size={15} /> Back to Explore</a>
          <a href={`/assistant?event=${id}`} className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><Bot size={15} /> Back to AI assistant</a>
        </div>

        {state === "loading" && <p className="mt-8 text-sm text-zinc-500">Loading…</p>}

        {(state === "missing" || state === "error") && (
          <div className="mt-8 rounded-2xl border border-white/10 bg-white/[0.03] p-10 text-center">
            <p className="text-lg font-medium">{state === "missing" ? "We couldn't find that walk" : "Couldn't load this walk"}</p>
            <a href="/explore" className="mt-5 inline-block rounded-full bg-orange-500 px-5 py-2 text-sm font-semibold text-black">Browse walks</a>
          </div>
        )}

        {state === "ready" && walk && (
          <>
            <PhotoFrame src={eventPhoto(walk)} alt={`${walk.title}, ${walk.location}, ${walk.city}`} className="mt-6 h-56 rounded-3xl sm:h-72" sizes="(min-width: 1024px) 1100px, 100vw" priority>
              <div className="absolute bottom-5 left-6 right-6">
                <span className="rounded-full bg-black/60 px-3 py-1 text-xs">{walk.style} · {walk.level}</span>
                <h1 className="mt-3 text-3xl font-semibold sm:text-4xl">{walk.title}</h1>
              </div>
            </PhotoFrame>

            {walk.status === "pending_approval" && (
              <div role="status" className="mt-6 flex gap-3 rounded-2xl border border-yellow-400/30 bg-yellow-500/[0.07] p-4 text-sm">
                <Hourglass size={20} className="mt-0.5 shrink-0 text-yellow-300" />
                <div>
                  <p className="font-medium text-yellow-100">Thank you for submitting your walk! It&apos;s awaiting approval from the PhotoWalk team.</p>
                  <p className="mt-1 text-zinc-300">
                    Our admin is kindly reviewing the walk&apos;s purpose and your host details. Only you can see this page for now. Once it&apos;s approved, it will be
                    published for everyone, and you&apos;ll see each guest&apos;s name, email, phone number and camera here as they book. We appreciate your patience.
                  </p>
                </div>
              </div>
            )}
            {walk.status === "rejected" && (
              <div role="status" className="mt-6 flex gap-3 rounded-2xl border border-red-400/30 bg-red-500/[0.07] p-4 text-sm">
                <Info size={20} className="mt-0.5 shrink-0 text-red-300" />
                <div>
                  <p className="font-medium text-red-100">This walk was denied by the PhotoWalk admin.</p>
                  <p className="mt-1 text-zinc-300">Reason from the PhotoWalk team: &ldquo;{walk.review_note || "No reason given"}&rdquo;</p>
                  <p className="mt-1 text-zinc-400">If this walk was previously published, its confirmed and waitlisted bookings have been cancelled.</p>
                  <p className="mt-1 text-zinc-400">Please update the walk using &ldquo;Edit walk&rdquo;. Saving your changes sends it back for review.</p>
                </div>
              </div>
            )}
            <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_320px]">
              <div className="space-y-8">
                <section>
                  <h2 className="text-lg font-semibold">About this walk</h2>
                  <p className="mt-2 text-sm leading-relaxed text-zinc-300">{walk.description}</p>
                </section>
                <section>
                  <h2 className="flex items-center gap-2 text-lg font-semibold"><Backpack size={18} className="text-orange-400" /> What to bring</h2>
                  <ul className="mt-3 list-inside list-disc space-y-1 text-sm text-zinc-300">
                    {walk.equipment.split(";").map((item) => <li key={item}>{item.trim()}</li>)}
                  </ul>
                </section>
                {walk.organizer_id && (
                  <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-5">
                    <h2 className="text-lg font-semibold">Meet your host</h2>
                    <div className="mt-4 flex flex-wrap items-center gap-4">
                      <HostAvatar name={walk.organizer} src={host?.avatar ?? walk.organizer_avatar} />
                      <div className="min-w-0 flex-1">
                        <p className="font-medium">{walk.organizer}</p>
                        {host && (
                          <p className="text-xs text-zinc-400">
                            {host.city ? `${host.city} · ` : ""}Member since {new Date(host.member_since).toLocaleDateString("en-IN", { month: "short", year: "numeric" })}
                          </p>
                        )}
                      </div>
                      <a href={`/hosts/${walk.organizer_id}`} className="rounded-full border border-white/15 px-4 py-2 text-xs text-zinc-200 transition hover:border-orange-400">View profile</a>
                    </div>
                    {host && <div className="mt-4"><HostStats stats={host.stats} /></div>}
                  </section>
                )}
                <WhosGoing eventId={id} refreshKey={`${user?.id ?? user}-${booking?.id ?? ""}-${booking?.status ?? ""}`} />
                {advice ? (
                  <section className="rounded-2xl border border-orange-400/20 bg-orange-500/[0.05] p-5">
                    <h2 className="flex items-center gap-2 text-lg font-semibold"><Camera size={18} className="text-orange-400" /> Photography Expert: your plan</h2>
                    <p className="mt-1 text-xs text-zinc-500">Tuned for your {advice.camera.known ? advice.camera.camera_type.toLowerCase() : "camera"} · {advice.camera.experience} · {advice.time_of_day} light</p>
                    <h3 className="mt-4 text-sm font-medium text-orange-200">Bring</h3>
                    <ul className="mt-1 list-inside list-disc space-y-1 text-sm text-zinc-300">{advice.equipment.map((i) => <li key={i}>{i}</li>)}</ul>
                    <h3 className="mt-4 text-sm font-medium text-orange-200">Tips</h3>
                    <ul className="mt-1 list-inside list-disc space-y-1 text-sm text-zinc-300">{advice.tips.map((i) => <li key={i}>{i}</li>)}</ul>
                    <h3 className="mt-4 text-sm font-medium text-orange-200">Settings</h3>
                    <p className="mt-1 text-sm text-zinc-300">{advice.settings}</p>
                    <h3 className="mt-4 text-sm font-medium text-orange-200">Themes to chase</h3>
                    <p className="mt-1 text-sm text-zinc-300">{advice.themes.join(" · ")}</p>
                  </section>
                ) : (
                  user === null && <p className="text-sm text-zinc-500"><a href={loginUrl} className="text-orange-400 underline">Log in</a> to get a personal photography plan for this walk, based on your camera.</p>
                )}
              </div>

              <aside className="h-fit space-y-4 rounded-2xl border border-white/10 bg-white/[0.04] p-5">
                <p className="text-2xl font-semibold">{walk.fee === 0 ? "Free" : `₹${walk.fee}`}</p>
                <ul className="space-y-3 text-sm text-zinc-300">
                  <li className="flex gap-2"><Calendar size={16} className="mt-0.5 text-orange-400" />{new Date(walk.date).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })} · {walk.start_time}</li>
                  <li className="flex gap-2"><Clock size={16} className="mt-0.5 text-orange-400" />Ends {walk.end_time}</li>
                  <li className="flex gap-2"><MapPin size={16} className="mt-0.5 text-orange-400" />{walk.location}, {walk.city}</li>
                  <li className="flex gap-2"><User size={16} className="mt-0.5 text-orange-400" /><span>Hosted by {walk.organizer_id ? <a href={`/hosts/${walk.organizer_id}`} className="text-orange-300 underline-offset-2 hover:underline">{walk.organizer}</a> : walk.organizer}</span></li>
                  <li className="flex gap-2"><Users size={16} className="mt-0.5 text-orange-400" />{walk.spots_left} of {walk.capacity} places left</li>
                </ul>
                {user && live ? (
                  <p className="rounded-xl border border-white/10 bg-black/20 p-3 text-xs text-zinc-400">
                    Booking as <span className="font-medium text-zinc-100">{user.name}</span> ({user.email}).{" "}
                    <button onClick={logout} className="text-orange-400 underline">Not you? Log out</button>
                  </p>
                ) : user === null ? (
                  <p className="text-xs text-zinc-400">Reserving needs your account details. Log in, or sign up if you are new.</p>
                ) : null}
                {user && user.id === walk.organizer_id && !ended && (
                  <a href={`/create-event?edit=${walk.id}`} className="flex w-full items-center justify-center gap-2 rounded-full border border-orange-400/60 py-3 text-sm font-semibold text-orange-300 transition hover:bg-orange-500/10">
                    <Pencil size={15} /> Edit walk
                  </a>
                )}
                {live && <button onClick={reserve} disabled={user === undefined || ended || booking?.status === "confirmed" || booking?.status === "waitlisted" || (check !== null && !check.can_register) || reserving} className="w-full rounded-full bg-orange-500 py-3 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-60">
                  {ended ? "This walk has ended" : !user ? "Log in to reserve" : reserving ? "Reserving…" : booking || (check && !check.can_register) ? "Registered" : check?.would_be === "waitlisted" ? "Join waitlist" : "Reserve a spot"}
                </button>}
                {!live && <p className="rounded-xl border border-white/10 bg-black/20 p-3 text-center text-xs text-zinc-400">Bookings open once the walk is approved.</p>}
                {user === null && (
                  <p className="text-center text-xs text-zinc-500">New here? <a href={`/signup?next=${encodeURIComponent(`/events/${id}`)}`} className="text-orange-400 underline">Create an account</a></p>
                )}
                {check && !check.can_register && !booking && (
                  <p role="status" className="text-xs text-zinc-400">{check.reason}</p>
                )}
                {check?.can_register && check.would_be === "waitlisted" && (
                  <p role="status" className="text-xs text-zinc-400">This walk is full. You will be added to the waitlist, not confirmed.</p>
                )}
                {booking && (
                  <p role="status" className="flex gap-2 rounded-xl border border-orange-400/30 bg-orange-500/10 p-3 text-xs text-orange-100">
                    <Info size={15} className="mt-0.5 shrink-0" />
                    <span>
                      {booking.message}{" "}
                      <a href="/bookings" className="underline">View my bookings</a>
                    </span>
                  </p>
                )}
                {error && <p role="alert" className="text-xs text-red-400">{error}</p>}
                {walk.is_sample && <p className="text-xs text-zinc-500">Sample event (synthetic demo data), not a real confirmed event.</p>}
              </aside>
            </div>
          </>
        )}
      </div>
      {dialogOpen && walk && (
        <MatchDialog
          title={walk.title}
          match={match}
          error={matchError}
          waitlisted={check?.would_be === "waitlisted"}
          confirming={reserving}
          savedPhone={user?.phone ?? ""}
          onConfirm={confirmReservation}
          onClose={closeDialog}
        />
      )}
    </main>
  );
}
