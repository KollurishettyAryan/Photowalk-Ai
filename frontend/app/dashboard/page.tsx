"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, type Advice, type Booking, type DiscoveryResult } from "@/lib/api";
import { useSession } from "@/hooks/use-session";
import { PhotoFrame } from "@/components/photo-frame";
import { eventPhoto } from "@/lib/photos";
import {
  ArrowUpRight,
  Bot,
  CalendarDays,
  Camera,
  ChevronRight,
  Compass,
  MapPin,
  Plus,
  Sparkles,
} from "lucide-react";

type Profile = {
  location?: string;
  customLocation?: string;
  interests?: string[];
  cameraType?: string;
  experience?: string;
};

export default function DashboardPage() {
  const router = useRouter();
  const session = useSession();
  const [profile, setProfile] = useState<Profile>({});
  const [assistantText, setAssistantText] = useState("");
  const [picks, setPicks] = useState<DiscoveryResult | null>(null);
  const [picksError, setPicksError] = useState(false);
  const [nextWalk, setNextWalk] = useState<Booking | null>(null);
  const [advice, setAdvice] = useState<Advice | null>(null);

  useEffect(() => {
    if (session.loading || !session.onboardingCompleted) return;
    api.photographyAdvice().then(setAdvice).catch(() => setAdvice(null));
  }, [session.loading, session.onboardingCompleted]);

  useEffect(() => {
    if (session.loading || !session.onboardingCompleted) return;
    api
      .listBookings()
      .then((r) => setNextWalk(r.bookings.find((b) => !b.past && b.status !== "cancelled") ?? null))
      .catch(() => setNextWalk(null));
  }, [session.loading, session.onboardingCompleted]);

  useEffect(() => {
    if (session.loading || !session.onboardingCompleted) return;
    api.discover().then(setPicks).catch(() => setPicksError(true));
  }, [session.loading, session.onboardingCompleted]);

  useEffect(() => {
    if (session.loading) return;
    if (!session.onboardingCompleted) {
      router.replace("/onboarding");
      return;
    }
    api
      .getPreferences()
      .then((result) => setProfile(result.preferences ?? {}))
      .catch(() => setProfile({}));
  }, [session.loading, session.onboardingCompleted, router]);

  if (session.loading || !session.onboardingCompleted) {
    return <main className="min-h-screen bg-[#101010]" aria-busy="true" />;
  }

  const city =
    profile.location === "Other"
      ? profile.customLocation || "your city"
      : profile.location || "your city";
  const firstName = session.user?.name.split(" ")[0] ?? "there";
  const hour = new Date().getHours();
  const greeting =
    hour < 12 ? "Good morning" :
    hour < 17 ? "Good afternoon" :
    "Good evening";

  return (
    <main className="min-h-screen bg-[#101010]">
      <nav className="border-b border-white/10 bg-[#101010]/95 px-6 py-5 lg:px-10">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <a href="/" className="flex items-center gap-2 text-lg font-semibold tracking-tight text-white">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-orange-500 text-black"><Camera size={18} /></span>
            PhotoWalk<span className="text-orange-400">AI</span>
          </a>
          <div className="hidden items-center gap-7 text-sm text-zinc-400 md:flex">
            <a href="/dashboard" className="text-white">Dashboard</a>
            <a href="/explore" className="transition hover:text-white">Explore walks</a>
            <a href="/bookings" className="transition hover:text-white">My bookings</a>
            <a href="/create-event" className="transition hover:text-white">Host a walk</a>
                        <a href="#ai-assistant" onClick={(e) => { e.preventDefault(); document.getElementById("ai-assistant")?.scrollIntoView({ behavior: "smooth", block: "end" }); }} className="transition hover:text-white">AI assistant</a>
            {session.user?.role === "admin" && <a href="/admin" className="transition hover:text-white">Admin</a>}
          </div>
          <div className="flex items-center gap-3">
            <a href="/profile" className="hidden rounded-full border border-white/15 px-4 py-2 text-xs text-zinc-300 transition hover:border-orange-400 hover:text-white sm:block">Profile</a>
            <button onClick={session.logout} className="rounded-full border border-white/15             px-4 py-2 text-xs text-zinc-300 transition hover:border-orange-400 hover:text-white">Log out</button>
            <div title={session.user?.email} className="flex h-9 w-9 items-center justify-center rounded-full bg-orange-500 text-sm font-semibold text-black">{firstName.charAt(0).toUpperCase()}</div>
          </div>
        </div>
      </nav>

      <div className="mx-auto max-w-7xl px-6 py-10 lg:px-10 lg:py-14">
        <header className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
          <div>
            <p className="mb-3 flex items-center gap-2 text-sm text-orange-400"><Sparkles size={15} /> Your personal photo space</p>
            <h1 className="text-4xl font-semibold tracking-tight text-white sm:text-5xl">{greeting}, {firstName}.</h1>
            <p className="mt-3 text-zinc-400">A few frames worth chasing in {city} this week.</p>
          </div>
          <a href="/explore" className="flex w-fit items-center gap-2 rounded-full bg-orange-500 px-5 py-3 text-sm font-semibold text-black transition hover:bg-orange-400"><Compass size={17} /> Explore all walks</a>
        </header>

        <section className="mt-10 grid gap-5 lg:grid-cols-[1.4fr_0.6fr]">
          <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 sm:p-8">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.22em] text-orange-400">Picked for your perspective</p>
                <h2 className="mt-3 text-2xl font-semibold text-white">Walks you might love</h2>
              </div>
              <Sparkles className="text-orange-400" size={21} />
            </div>
            {picks === null && !picksError && <p className="mt-7 text-sm text-zinc-500">Your Discovery Agent is picking walks…</p>}
            {picksError && <p role="alert" className="mt-7 text-sm text-red-400">Couldn&apos;t load recommendations. Browse all walks instead.</p>}
            {picks && picks.recommendations.length === 0 && <p className="mt-7 text-sm text-zinc-400">{picks.message} <a href="/explore" className="text-orange-400 underline">Browse all walks</a></p>}
            <div className="mt-7 grid gap-4 md:grid-cols-2">
              {picks?.recommendations.slice(0, 4).map(({ event, score, reasons }, i) => (
                <a key={event.id} href={`/events/${event.id}`} className="group overflow-hidden rounded-2xl border border-white/10 bg-[#181818]">
                  <PhotoFrame src={eventPhoto(event)} alt={`${event.title}, ${event.city}`} className="h-40" sizes="(min-width: 1024px) 30vw, 100vw" priority={i < 2}>
                    <span className="absolute right-3 top-3 rounded-full bg-black/55 px-3 py-1 text-[11px] text-orange-200 backdrop-blur">Relevance {score}/100</span>
                  </PhotoFrame>
                  <div className="p-4">
                    <h3 className="font-medium text-white">{event.title}</h3>
                    <p className="mt-2 flex items-center gap-1.5 text-xs text-zinc-500"><MapPin size={13} /> {event.location}, {event.city}</p>
                    <p className="mt-1 text-xs text-zinc-400">{new Date(event.date).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })} · {event.start_time}</p>
                    <p className="mt-3 text-xs text-orange-200/80">{reasons.slice(0, 2).join(" · ")}</p>
                    <div className="mt-4 flex items-center justify-between border-t border-white/10 pt-3 text-xs">
                      <span className="text-zinc-500">{event.style} · {event.level}{event.is_sample ? " · sample" : ""}</span>
                      <ChevronRight className="text-zinc-500 transition group-hover:text-orange-400" size={15} />
                    </div>
                  </div>
                </a>
              ))}
            </div>
          </div>

          <div className="rounded-3xl bg-orange-500 p-6 text-black sm:p-8">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-black/60">Your photo profile</p>
            <div className="mt-8 flex h-14 w-14 items-center justify-center rounded-2xl bg-black/10"><Camera size={26} /></div>
            <h2 className="mt-5 text-2xl font-semibold">{profile.cameraType || "Your camera kit"}</h2>
            <p className="mt-2 text-sm text-black/65">{profile.experience || "Tell us your experience"} photographer · {city}</p>
            <div className="mt-7 flex flex-wrap gap-2">
              {(profile.interests?.length ? profile.interests.slice(0, 3) : ["Street", "Travel", "Portrait"]).map((interest) => <span key={interest} className="rounded-full bg-black/10 px-3 py-1.5 text-xs">{interest}</span>)}
            </div>
            <a href="/profile" className="mt-8 flex items-center gap-2 text-sm font-semibold">Update profile <ArrowUpRight size={15} /></a>
          </div>
        </section>

        <section className="mt-5 grid gap-5 lg:grid-cols-[0.9fr_1.1fr]">
          <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 sm:p-8">
            <div className="flex items-center justify-between">
              <div><p className="text-xs font-semibold uppercase tracking-[0.22em] text-orange-400">Coming up</p><h2 className="mt-3 text-2xl font-semibold text-white">Your next walk</h2></div>
              <CalendarDays size={21} className="text-zinc-500" />
            </div>
            {nextWalk ? (
              <div className="mt-7 overflow-hidden rounded-2xl border border-orange-400/25 bg-orange-400/10">
                <PhotoFrame src={eventPhoto(nextWalk.event)} alt={`${nextWalk.event.title}, ${nextWalk.event.city}`} className="h-32" sizes="(min-width: 1024px) 35vw, 100vw" />
                <div className="p-5">
                <div className="flex items-start justify-between gap-4"><div><p className="text-sm font-medium text-orange-200">{new Date(nextWalk.event.date).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })} · {nextWalk.event.start_time}</p><h3 className="mt-2 text-xl font-medium text-white">{nextWalk.event.title}</h3></div><span className="rounded-full bg-orange-500 px-2.5 py-1 text-[11px] font-semibold text-black capitalize">{nextWalk.status}</span></div>
                <p className="mt-4 flex items-center gap-2 text-sm text-zinc-400"><MapPin size={14} /> {nextWalk.event.location}, {nextWalk.event.city}</p>
                </div>
              </div>
            ) : (
              <div className="mt-7 rounded-2xl border border-white/10 bg-white/[0.03] p-5 text-sm text-zinc-400">
                You haven&apos;t booked a walk yet. <a href="/explore" className="text-orange-400 underline">Find one</a>
              </div>
            )}
            <a href="/bookings" className="mt-5 flex items-center gap-1 text-sm text-zinc-400 transition hover:text-orange-400">View booking details <ArrowRightSmall /></a>
          </div>

          <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 sm:p-8">
            <div className="flex items-center justify-between">
              <div><p className="text-xs font-semibold uppercase tracking-[0.22em] text-orange-400">Try this on your next walk</p><h2 className="mt-3 text-2xl font-semibold text-white">A small challenge</h2></div>
              <Sparkles size={21} className="text-orange-400" />
            </div>
            {advice ? (
              <>
                <div className="mt-7 flex gap-5">
                  <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-2xl">◌</div>
                  <div><h3 className="text-lg font-medium text-white">{advice.style} challenge</h3><p className="mt-2 max-w-md text-sm leading-6 text-zinc-400">{advice.challenge}</p></div>
                </div>
                <div className="mt-7 flex items-center gap-3 border-t border-white/10 pt-5 text-xs text-zinc-500"><Bot size={15} className="text-orange-400" /> Photography Expert · tuned for {advice.camera.known ? advice.camera.camera_type : "your camera"} · {advice.camera.experience}</div>
              </>
            ) : (
              <p className="mt-7 text-sm text-zinc-500">The Photography Expert is preparing your challenge…</p>
            )}
          </div>
        </section>

        <section id="ai-assistant" className="mt-5 scroll-mt-6 rounded-3xl border border-white/10 bg-[#181818] p-6 sm:p-8">
          <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
            <div><p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.22em] text-orange-400"><Bot size={15} /> Ask your AI photography assistant</p><h2 className="mt-3 text-2xl font-semibold text-white">What are you curious about?</h2><p className="mt-2 text-sm text-zinc-500">Get advice tuned to your camera, experience, and next walk.</p></div>
            <a href="/assistant" className="flex w-fit items-center gap-2 rounded-full border border-white/15 px-4 py-2.5 text-sm text-zinc-300 transition hover:border-orange-400 hover:text-white">Open assistant <ArrowUpRight size={15} /></a>
          </div>
                      <form action="/assistant" className="mt-7 flex flex-col gap-3 rounded-2xl border border-white/10 bg-black/20 p-2 sm:flex-row">
                        <input name="q" value={assistantText} onChange={(event) => setAssistantText(event.target.value)} placeholder="e.g. What should I carry for a night walk?" className="min-w-0 flex-1 bg-transparent px-3 py-3 text-sm text-white outline-none placeholder:text-zinc-600" />
                        <button type="submit" className="flex items-center justify-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-semibold text-black transition hover:bg-orange-100"><Plus size={16} /> Ask assistant</button>
                      </form>
        </section>
      </div>
    </main>
  );
}

function ArrowRightSmall() {
  return <ChevronRight size={15} />;
}
