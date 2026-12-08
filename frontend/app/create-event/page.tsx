"use client";

import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, Bot, Camera, CheckCircle2, ShieldCheck, Sparkles } from "lucide-react";
import { useSession } from "@/hooks/use-session";
import { api, type EventItem, type PlanResult, type SafetyResult } from "@/lib/api";
import { walkCategories, walkCities, walkLevels } from "@/lib/sample-walks";
import { CoverPhotoPicker, type CoverMode } from "@/components/cover-photo-picker";
import { PhotoFrame } from "@/components/photo-frame";

type Form = {
  title: string;
  city: string;
  area: string;
  category: string;
  level: string;
  date: string;
  time: string;
  endTime: string;
  spots: string;
  price: string;
  description: string;
};

const empty: Form = { title: "", city: "", area: "", category: "", level: "", date: "", time: "", endTime: "", spots: "10", price: "0", description: "" };

const inputClass =
  "w-full rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2.5 text-sm text-zinc-100 outline-none transition focus:border-orange-400";

function validate(f: Form): Partial<Record<keyof Form, string>> {
  const e: Partial<Record<keyof Form, string>> = {};
  if (f.title.trim().length < 5) e.title = "Give your walk a title of at least 5 characters.";
  if (!f.city) e.city = "Choose a city.";
  if (!f.area.trim()) e.area = "Add the meeting area.";
  if (!f.category) e.category = "Choose a category.";
  if (!f.level) e.level = "Choose a level.";
  if (!f.date) e.date = "Pick a date.";
  else if (new Date(f.date) < new Date(new Date().toDateString())) e.date = "The date can't be in the past.";
  if (!f.time) e.time = "Pick a start time.";
  if (!f.endTime) e.endTime = "Pick an end time.";
  else if (f.time && f.endTime <= f.time) e.endTime = "End time must be after the start time.";
  const spots = Number(f.spots);
  if (!Number.isInteger(spots) || spots < 2 || spots > 20) e.spots = "Between 2 and 20 places.";
  const price = Number(f.price);
  if (!Number.isFinite(price) || price < 0 || price > 5000) e.price = "Enter 0 to 5000.";
  if (f.description.trim().length < 30) e.description = "Describe the walk in at least 30 characters.";
  return e;
}

function coverFor(url: string | null, city: string): string {
  if (!url) return "";
  const folder = url.match(/^\/api\/pictures\/([^/]+)\//)?.[1];
  return folder && decodeURIComponent(folder).toLowerCase() !== city.toLowerCase() ? "" : url;
}

export default function CreateEventPage() {
  const session = useSession();
  const [form, setForm] = useState<Form>(empty);
  const [errors, setErrors] = useState<Partial<Record<keyof Form, string>>>({});
  const [submitted, setSubmitted] = useState<EventItem | null>(null);
  const [saving, setSaving] = useState(false);
  const [serverError, setServerError] = useState("");
  const [idea, setIdea] = useState("");
  const [plan, setPlan] = useState<PlanResult | null>(null);
  const [safety, setSafety] = useState<SafetyResult | null>(null);
  const [planning, setPlanning] = useState(false);
  const [cover, setCover] = useState<{ mode: CoverMode; url: string | null }>({ mode: "auto", url: null });
  const [coverError, setCoverError] = useState("");
  // Set when the page is opened as /create-event?edit=<id> for one of the host's upcoming walks.
  const [editing, setEditing] = useState<EventItem | null>(null);
  const [editState, setEditState] = useState<"none" | "loading" | "ready" | "ended" | "missing">("none");

  useEffect(() => {
    if (session.loading) return;
    const editId = Number(new URLSearchParams(window.location.search).get("edit"));
    if (!editId) return;
    setEditState("loading");
    api
      .myEvents()
      .then(({ events }) => {
        const walk = events.find((e) => e.id === editId);
        if (!walk) return setEditState("missing");
        if (walk.date < new Date().toLocaleDateString("en-CA")) return setEditState("ended");
        setEditing(walk);
        setForm({
          title: walk.title, city: walk.city, area: walk.location, category: walk.style, level: walk.level,
          date: walk.date, time: walk.start_time, endTime: walk.end_time, spots: String(walk.capacity),
          price: String(walk.fee), description: walk.description,
        });
        setEditState("ready");
      })
      .catch(() => setEditState("missing"));
  }, [session.loading]);

  if (session.loading) return <main className="min-h-screen bg-[#0b0b0d]" />;

  const set = (key: keyof Form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const draftWithAi = async () => {
    setPlanning(true);
    setServerError("");
    try {
      const result = await api.planEvent(idea);
      const d = result.draft;
      const text = (v: string | number | null) => (v === null || v === undefined ? "" : String(v));
      setForm({
        title: text(d.title), city: text(d.city), area: text(d.location), category: text(d.style), level: text(d.level),
        date: text(d.date), time: text(d.start_time), endTime: text(d.end_time), spots: text(d.capacity) || "10",
        price: text(d.fee) || "0", description: text(d.description),
      });
      setPlan(result);
      setSafety(result.safety);
      setErrors({});
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "The planner is unavailable");
    } finally {
      setPlanning(false);
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const found = validate(form);
    setErrors(found);
    const missingUpload = cover.mode === "upload" && !cover.url;
    setCoverError(missingUpload ? "Upload a photo, or switch to automatic." : "");
    if (Object.keys(found).length > 0 || missingUpload) return;
    setSaving(true);
    setServerError("");
    try {
      const payload = {
        title: form.title,
        description: form.description,
        city: form.city,
        location: form.area,
        date: form.date,
        start_time: form.time,
        end_time: form.endTime,
        style: form.category,
        level: form.level,
        capacity: Number(form.spots),
        fee: Number(form.price),
        equipment: plan?.draft.equipment ? String(plan.draft.equipment) : editing?.equipment ?? "",
        // Empty lets the Event Planner choose on save (or keeps the current cover when editing); a pick from another city's folder (city changed afterwards) is dropped.
        image_url: coverFor(cover.url, form.city),
      };
      const review = await api.safetyCheck(payload);
      setSafety(review);
      if (!review.can_publish) return;
      setSubmitted(editing ? await api.updateEvent(editing.id, payload) : await api.createEvent(payload));
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "Could not save the event");
    } finally {
      setSaving(false);
    }
  };

  const field = (key: keyof Form, label: string, control: React.ReactNode) => (
    <label className="block">
      <span className="mb-1.5 block text-sm text-zinc-300">{label}</span>
      {control}
      {errors[key] && <span role="alert" className="mt-1 block text-xs text-red-400">{errors[key]}</span>}
    </label>
  );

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
        <div className="flex flex-wrap gap-5">
          <a href="/dashboard" className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><ArrowLeft size={15} /> Back to dashboard</a>
          <a href="/assistant" className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><Bot size={15} /> Back to AI assistant</a>
        </div>

        {editState === "loading" || editState === "missing" || editState === "ended" ? (
          <div className="mt-8 rounded-3xl border border-white/10 bg-white/[0.04] p-8 text-center text-sm text-zinc-300">
            {editState === "loading" ? "Loading your walk…" : editState === "ended" ? "This walk has already taken place, so it can't be edited." : "We couldn't find that walk among the walks you host."}
            {editState !== "loading" && <a href="/profile" className="mt-5 block text-orange-400 underline">Go to your walks</a>}
          </div>
        ) : submitted ? (
          <div className="mt-8 rounded-3xl border border-white/10 bg-white/[0.04] p-8 text-center">
            {submitted.image && <PhotoFrame src={submitted.image} alt={submitted.title} className="mb-6 h-48 rounded-2xl" shade={false} />}
            <CheckCircle2 size={40} className="mx-auto text-orange-400" />
            <h1 className="mt-4 text-2xl font-semibold">{editing && submitted.status === "published" ? "Changes saved" : submitted.status === "published" ? "Your walk is live" : editing ? "Changes saved and sent for review" : "Submitted for admin approval"}</h1>
            <p className="mt-2 text-sm text-zinc-300">&ldquo;{submitted.title}&rdquo; in {submitted.location}, {submitted.city} on {submitted.date} at {submitted.start_time}.</p>
            {submitted.status !== "published" && (
              <p className="mt-4 rounded-xl border border-orange-400/30 bg-orange-500/10 p-3 text-xs text-orange-100">
                Thank you! Your walk is saved and is now awaiting approval from the PhotoWalk team. Our admin will check the walk&apos;s purpose and your host details, then
                either publish it for everyone or send it back with a reason. You can follow its status on the walk&apos;s page or under &ldquo;Your hosting&rdquo; on your profile.
              </p>
            )}
            {serverError && <p role="alert" className="mt-3 text-xs text-red-400">{serverError}</p>}
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <a href={`/events/${submitted.id}`} className="rounded-full bg-orange-500 px-5 py-2 text-sm font-semibold text-black transition hover:bg-orange-400">{submitted.status === "published" ? "View event" : "View your walk"}</a>
              {editing ? (
                <a href="/profile" className="rounded-full border border-white/15 px-5 py-2 text-sm transition hover:border-orange-400">Back to your walks</a>
              ) : (
                <button onClick={() => { setSubmitted(null); setForm(empty); setCover({ mode: "auto", url: null }); }} className="rounded-full border border-white/15 px-5 py-2 text-sm transition hover:border-orange-400">Create another</button>
              )}
              <a href="/explore" className="rounded-full border border-white/15 px-5 py-2 text-sm transition hover:border-orange-400">Browse walks</a>
            </div>
          </div>
        ) : (
          <form onSubmit={submit} noValidate className="mt-6 space-y-5">
            <div>
              <p className="text-sm text-orange-400">Host a PhotoWalk</p>
              <h1 className="mt-1 text-3xl font-semibold">{editing ? "Edit your walk" : "Create an event"}</h1>
              <p className="mt-2 flex items-start gap-2 text-sm text-zinc-400"><ShieldCheck size={16} className="mt-0.5 shrink-0 text-orange-400" />{editing ? "Changes go through the same safety check. People already booked keep the price they paid." : "Every event is reviewed by an admin before it is published."}</p>
            </div>

            {!editing && (
            <div className="rounded-2xl border border-orange-400/30 bg-orange-500/[0.06] p-4">
              <p className="flex items-center gap-2 text-sm font-medium text-orange-300"><Sparkles size={15} /> Draft with AI (Event Planner)</p>
              <textarea rows={2} value={idea} onChange={(e) => setIdea(e.target.value)} className={`${inputClass} mt-3`}
                placeholder="e.g. A street photography walk in Bangalore for 15 people next Sunday, charging ₹199" />
              <button type="button" onClick={draftWithAi} disabled={planning || idea.trim().length < 10}
                className="mt-3 rounded-full bg-orange-500 px-4 py-2 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-50">
                {planning ? "Drafting…" : "Create draft"}
              </button>
              {plan && (
                <div className="mt-4 space-y-2 text-xs text-zinc-300">
                  <p>{plan.notice}</p>
                  <p>Filled from your idea: {plan.stated.join(", ") || "nothing"}. Suggested by the agent (please check): {plan.suggested.join(", ") || "nothing"}.</p>
                  {plan.missing.length > 0 && (
                    <div className="rounded-lg border border-white/10 bg-black/30 p-3">
                      <p className="font-medium text-zinc-100">I still need from you:</p>
                      <ul className="mt-1 list-disc pl-5">{plan.missing.map((m) => <li key={m.field}>{m.question}</li>)}</ul>
                    </div>
                  )}
                </div>
              )}
            </div>
            )}

            {safety && safety.flags.length > 0 && (
              <div role="alert" className={`rounded-2xl border p-4 text-sm ${safety.can_publish ? "border-yellow-400/30 bg-yellow-500/10" : "border-red-400/30 bg-red-500/10"}`}>
                <p className="font-medium">Trust &amp; Safety review: {safety.can_publish ? "please check these points" : "fix these before saving"}</p>
                <ul className="mt-2 list-disc pl-5 text-xs text-zinc-200">
                  {safety.flags.map((f, i) => <li key={i}><span className="uppercase">{f.severity}</span> · {f.message}</li>)}
                </ul>
              </div>
            )}

            {field("title", "Event title", <input value={form.title} onChange={set("title")} placeholder="e.g. Sunrise at the Lake" className={inputClass} />)}
            <div className="grid gap-4 sm:grid-cols-2">
              {field("city", "City", <select value={form.city} onChange={set("city")} className={inputClass}><option value="">Select city</option>{walkCities.map((c) => <option key={c}>{c}</option>)}</select>)}
              {field("area", "Meeting area", <input value={form.area} onChange={set("area")} placeholder="e.g. Cubbon Park" className={inputClass} />)}
              {field("category", "Category", <select value={form.category} onChange={set("category")} className={inputClass}><option value="">Select category</option>{walkCategories.map((c) => <option key={c}>{c}</option>)}</select>)}
              {field("level", "Skill level", <select value={form.level} onChange={set("level")} className={inputClass}><option value="">Select level</option>{walkLevels.map((l) => <option key={l}>{l}</option>)}</select>)}
              {field("date", "Date", <input type="date" value={form.date} onChange={set("date")} className={inputClass} />)}
              {field("time", "Start time", <input type="time" value={form.time} onChange={set("time")} className={inputClass} />)}
              {field("endTime", "End time", <input type="time" value={form.endTime} onChange={set("endTime")} className={inputClass} />)}
              {field("spots", "Places (2–20)", <input type="number" value={form.spots} onChange={set("spots")} className={inputClass} />)}
              {field("price", "Price in ₹ (0 for free)", <input type="number" value={form.price} onChange={set("price")} className={inputClass} />)}
            </div>
            {field("description", "Description", <textarea rows={5} value={form.description} onChange={set("description")} placeholder="What will participants shoot, learn and bring?" className={inputClass} />)}

                        {editing?.image && !cover.url && (
                          <div className="flex items-center gap-3 text-xs text-zinc-400">
                            <PhotoFrame src={editing.image} alt={`Current cover of ${editing.title}`} className="h-16 w-24 rounded-lg" sizes="96px" shade={false} />
                            Current cover photo. It stays unless you choose or upload a new one.
                          </div>
                        )}
                        <CoverPhotoPicker
                          fields={{ title: form.title, location: form.area, description: form.description, city: form.city, style: form.category }}
                          mode={cover.mode}
                          url={cover.url}
                          error={coverError}
                          skipHint={editing ? "If you skip this, the current cover stays." : undefined}
                          onChange={(mode, url) => { setCover({ mode, url }); if (url) setCoverError(""); }}
                        />

            {serverError && <p role="alert" className="text-sm text-red-400">{serverError}</p>}
            <button type="submit" disabled={saving} className="rounded-full bg-orange-500 px-6 py-3 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-60">{saving ? "Saving…" : editing ? "Save changes" : "Save event"}</button>
          </form>
        )}
      </div>
    </main>
  );
}
