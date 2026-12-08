"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Camera, CheckCircle2 } from "lucide-react";
import { useSession } from "@/hooks/use-session";
import { api, type EventItem, type HostProfile, type Preferences } from "@/lib/api";
import { HostAvatar } from "@/components/host-avatar";
import { HostStats } from "@/components/host-stats";
import { HostedWalks } from "@/components/hosted-walks";

const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_PHOTO_BYTES = 5 * 1024 * 1024;

const locations = ["Bangalore", "Hyderabad", "Chennai", "Mumbai", "Delhi", "Pune", "Other"];
const interestOptions = ["Street", "Nature", "Wildlife", "Portrait", "Architecture", "Travel", "Night", "Landscape"];
const cameraTypes = ["Smartphone", "DSLR", "Mirrorless", "Film Camera", "Other"];
const groupSizes = ["Small · 2–5 people", "Medium · 6–10 people", "Large · 11–20 people", "No preference"];
const experienceLevels = ["Beginner", "Intermediate", "Advanced", "Professional"];
const budgets = ["Free events", "Paid events", "No preference"];

const inputClass =
  "w-full rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2.5 text-sm text-zinc-100 outline-none transition focus:border-orange-400";

export default function ProfilePage() {
  const session = useSession();
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [host, setHost] = useState<HostProfile | null>(null);
  const [inReview, setInReview] = useState<EventItem[]>([]);
  const [photoBusy, setPhotoBusy] = useState(false);
  const [photoError, setPhotoError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const userId = session.user?.id;

  useEffect(() => {
    if (!userId) return;
    api.getHost(userId).then(setHost).catch(() => setHost(null));
    api
      .myEvents()
      .then((r) => setInReview(r.events.filter((e) => (e.status === "pending_approval" || e.status === "rejected") && e.date >= new Date().toLocaleDateString("en-CA"))))
      .catch(() => setInReview([]));
  }, [userId]);

  useEffect(() => {
    if (session.loading) return;
    api.getPreferences().then((r) => {
      if (!r.preferences) window.location.replace("/onboarding");
      else setPrefs(r.preferences);
    }).catch(() => setMessage({ kind: "error", text: "Couldn't load your profile. Please refresh." }));
  }, [session.loading]);

  if (session.loading || (!prefs && !message)) return <main className="min-h-screen bg-[#0b0b0d]" />;

  const update = <K extends keyof Preferences>(key: K, value: Preferences[K]) =>
    setPrefs((p) => (p ? { ...p, [key]: value } : p));

  const toggleInterest = (item: string) =>
    prefs && update("interests", prefs.interests.includes(item) ? prefs.interests.filter((i) => i !== item) : [...prefs.interests, item]);

  const save = async () => {
    if (!prefs) return;
    if (prefs.interests.length === 0) return setMessage({ kind: "error", text: "Pick at least one interest." });
    if (prefs.location === "Other" && !prefs.customLocation.trim()) return setMessage({ kind: "error", text: "Enter your city." });
    setSaving(true);
    setMessage(null);
    try {
      await api.savePreferences(prefs);
      setMessage({ kind: "ok", text: "Profile saved." });
    } catch (e) {
      setMessage({ kind: "error", text: e instanceof Error ? e.message : "Couldn't save your profile." });
    } finally {
      setSaving(false);
    }
  };

  const changePhoto = async (file: File | undefined) => {
    if (!file) return;
    if (!PHOTO_TYPES.includes(file.type)) return setPhotoError("Use a JPG, PNG or WebP image.");
    if (file.size > MAX_PHOTO_BYTES) return setPhotoError("The photo must be 5 MB or smaller.");
    setPhotoBusy(true);
    setPhotoError("");
    try {
      const { url } = await api.uploadPhoto(file);
      const { avatar } = await api.setAvatar(url);
      setHost((h) => (h ? { ...h, avatar } : h));
    } catch (e) {
      setPhotoError(e instanceof Error ? e.message : "Couldn't update your photo.");
    } finally {
      setPhotoBusy(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  };

  const removePhoto = async () => {
    setPhotoBusy(true);
    setPhotoError("");
    try {
      await api.setAvatar("");
      setHost((h) => (h ? { ...h, avatar: null } : h));
    } catch (e) {
      setPhotoError(e instanceof Error ? e.message : "Couldn't remove your photo.");
    } finally {
      setPhotoBusy(false);
    }
  };

  const chip = (active: boolean) =>
    `rounded-full border px-4 py-2 text-sm transition ${active ? "border-orange-400 bg-orange-500 text-black" : "border-white/15 text-zinc-300 hover:border-white/40"}`;

  return (
    <main className="min-h-screen bg-[#0b0b0d] text-zinc-100">
      <nav className="border-b border-white/10">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 lg:px-10">
          <a href="/" className="flex items-center gap-2 font-semibold">
            <Camera size={20} className="text-orange-400" /> PhotoWalk
            <span className="rounded bg-orange-500 px-1.5 text-xs font-bold text-black">AI</span>
          </a>
          <button onClick={session.logout} className="rounded-full border border-white/15 px-4 py-2 text-xs text-zinc-300 transition hover:border-orange-400">Log out</button>
        </div>
      </nav>

      <div className="mx-auto max-w-3xl px-6 py-10">
        <a href="/dashboard" className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><ArrowLeft size={15} /> Back to dashboard</a>
        <h1 className="mt-6 text-3xl font-semibold">Profile &amp; settings</h1>

        <section className="mt-6 rounded-2xl border border-white/10 bg-white/[0.04] p-5">
          <div className="flex flex-wrap items-center gap-4">
            <HostAvatar name={session.user?.name ?? ""} src={host?.avatar} size="lg" />
            <div className="min-w-0 flex-1">
              <p className="font-medium">{session.user?.name}</p>
              <p className="text-sm text-zinc-400">{session.user?.email}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <button onClick={() => fileInput.current?.click()} disabled={photoBusy} className="rounded-full bg-orange-500 px-4 py-1.5 text-xs font-semibold text-black transition hover:bg-orange-400 disabled:opacity-60">
                  {photoBusy ? "Saving…" : host?.avatar ? "Change photo" : "Upload photo"}
                </button>
                {host?.avatar && <button onClick={removePhoto} disabled={photoBusy} className="rounded-full border border-white/15 px-4 py-1.5 text-xs text-zinc-300 transition hover:border-red-400 disabled:opacity-60">Remove</button>}
                {userId && <a href={`/hosts/${userId}`} className="rounded-full border border-white/15 px-4 py-1.5 text-xs text-zinc-300 transition hover:border-orange-400">View public profile</a>}
              </div>
              <input ref={fileInput} type="file" accept={PHOTO_TYPES.join(",")} aria-label="Profile photo" className="hidden" onChange={(e) => changePhoto(e.target.files?.[0])} />
              {photoError && <p role="alert" className="mt-2 text-xs text-red-400">{photoError}</p>}
            </div>
          </div>
        </section>

        {host && (
          <section className="mt-8">
            <h2 className="mb-3 text-lg font-semibold">Your hosting</h2>
            <HostStats stats={host.stats} />
            {inReview.length > 0 && (
              <div className="mt-6">
                <h3 className="text-base font-semibold">Waiting on the admin <span className="text-sm font-normal text-zinc-500">({inReview.length})</span></h3>
                <ul className="mt-3 divide-y divide-white/10 rounded-2xl border border-white/10 bg-white/[0.03]">
                  {inReview.map((w) => (
                    <li key={w.id} className="flex flex-wrap items-start justify-between gap-3 px-4 py-3 text-sm">
                      <div className="min-w-0">
                        <p>
                          <a href={`/events/${w.id}`} className="font-medium hover:text-orange-300">{w.title}</a>
                          <span className="ml-2 text-xs text-zinc-500">{w.city} · {w.date}</span>
                        </p>
                        {w.status === "rejected" ? (
                          <p className="mt-1 text-xs text-red-300">Denied by the admin: {(w.review_note || "no reason given").replace(/[.!\s]+$/, "")}. Edit the walk to send it back for review.</p>
                        ) : (
                          <p className="mt-1 text-xs text-yellow-300">Awaiting admin approval. It isn&apos;t visible to members yet.</p>
                        )}
                      </div>
                      <a href={`/create-event?edit=${w.id}`} className="rounded-full border border-white/15 px-3 py-1 text-xs transition hover:border-orange-400">Edit</a>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {(host.upcoming.length > 0 || host.past.length > 0) && (
              <div className="mt-6"><HostedWalks upcoming={host.upcoming} past={host.past} owner="You" editable /></div>
            )}
          </section>
        )}

        {prefs && (
          <div className="mt-8 space-y-7">
            <div>
              <h2 className="mb-3 text-sm text-zinc-300">City</h2>
              <div className="flex flex-wrap gap-2">{locations.map((l) => <button key={l} onClick={() => update("location", l)} className={chip(prefs.location === l)}>{l}</button>)}</div>
              {prefs.location === "Other" && <input aria-label="Your city" value={prefs.customLocation} onChange={(e) => update("customLocation", e.target.value)} placeholder="Your city" className={`${inputClass} mt-3`} />}
            </div>
            <div>
              <h2 className="mb-3 text-sm text-zinc-300">Interests</h2>
              <div className="flex flex-wrap gap-2">{interestOptions.map((i) => <button key={i} onClick={() => toggleInterest(i)} className={chip(prefs.interests.includes(i))}>{i}</button>)}</div>
            </div>
            <div>
              <h2 className="mb-3 text-sm text-zinc-300">Equipment</h2>
              <div className="flex flex-wrap gap-2">{cameraTypes.map((c) => <button key={c} onClick={() => update("cameraType", c)} className={chip(prefs.cameraType === c)}>{c}</button>)}</div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <input aria-label="Camera brand and model" value={prefs.cameraModel} onChange={(e) => update("cameraModel", e.target.value)} placeholder="Camera brand & model (optional)" className={inputClass} />
                <input aria-label="Lens or extra kit" value={prefs.lensDetails} onChange={(e) => update("lensDetails", e.target.value)} placeholder="Lens or extra kit (optional)" className={inputClass} />
              </div>
            </div>
            <div>
              <h2 className="mb-3 text-sm text-zinc-300">Group size</h2>
              <div className="flex flex-wrap gap-2">{groupSizes.map((g) => <button key={g} onClick={() => update("groupSize", g)} className={chip(prefs.groupSize === g)}>{g}</button>)}</div>
            </div>
            <div>
              <h2 className="mb-3 text-sm text-zinc-300">Experience</h2>
              <div className="flex flex-wrap gap-2">{experienceLevels.map((x) => <button key={x} onClick={() => update("experience", x)} className={chip(prefs.experience === x)}>{x}</button>)}</div>
            </div>
            <div>
              <h2 className="mb-3 text-sm text-zinc-300">Budget</h2>
              <div className="flex flex-wrap gap-2">{budgets.map((b) => <button key={b} onClick={() => update("budget", b)} className={chip(prefs.budget === b)}>{b}</button>)}</div>
            </div>

            <div className="flex items-center gap-4">
              <button onClick={save} disabled={saving} className="rounded-full bg-orange-500 px-6 py-3 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-60">{saving ? "Saving…" : "Save changes"}</button>
              {message && (
                <p role={message.kind === "error" ? "alert" : "status"} className={`flex items-center gap-1.5 text-sm ${message.kind === "ok" ? "text-emerald-400" : "text-red-400"}`}>
                  {message.kind === "ok" && <CheckCircle2 size={16} />}{message.text}
                </p>
              )}
            </div>
          </div>
        )}
        {!prefs && message && <p role="alert" className="mt-8 text-sm text-red-400">{message.text}</p>}
      </div>
    </main>
  );
}
