"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useSession } from "@/hooks/use-session";
import {
  ArrowLeft,
  ArrowRight,
  Camera,
  Check,
  MapPin,
  Sparkles,
} from "lucide-react";

const locations = ["Bangalore", "Hyderabad", "Chennai", "Mumbai", "Delhi", "Pune", "Other"];
const interests = ["Street", "Nature", "Wildlife", "Portrait", "Architecture", "Travel", "Night", "Landscape"];
const cameraTypes = ["Smartphone", "DSLR", "Mirrorless", "Film Camera", "Other"];
const groupSizes = ["Small · 2–5 people", "Medium · 6–10 people", "Large · 11–20 people", "No preference"];
const experienceLevels = ["Beginner", "Intermediate", "Advanced", "Professional"];

type Answers = {
  location: string;
  customLocation: string;
  interests: string[];
  cameraType: string;
  cameraModel: string;
  lensDetails: string;
  groupSize: string;
  experience: string;
  budget: string;
};

const initialAnswers: Answers = {
  location: "",
  customLocation: "",
  interests: [],
  cameraType: "",
  cameraModel: "",
  lensDetails: "",
  groupSize: "",
  experience: "",
  budget: "No preference",
};

export default function OnboardingPage() {
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Answers>(initialAnswers);
  const [completed, setCompleted] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const session = useSession();

  const canContinue = [
    answers.location !== "" && (answers.location !== "Other" || answers.customLocation.trim() !== ""),
    answers.interests.length > 0,
    answers.cameraType !== "",
    true,
    answers.experience !== "",
  ][step];

  const update = <Key extends keyof Answers>(key: Key, value: Answers[Key]) => {
    setAnswers((current) => ({ ...current, [key]: value }));
  };

  const toggleInterest = (interest: string) => {
    update(
      "interests",
      answers.interests.includes(interest)
        ? answers.interests.filter((item) => item !== interest)
        : [...answers.interests, interest],
    );
  };

  const finishOnboarding = async () => {
    setSaving(true);
    setSaveError("");
    try {
      await api.savePreferences(answers);
      setCompleted(true);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : "Could not save your preferences");
    } finally {
      setSaving(false);
    }
  };

  if (session.loading) {
    return <main className="min-h-screen bg-[#101010]" aria-busy="true" />;
  }

  if (completed) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#101010] px-6 py-10">
        <section className="w-full max-w-xl rounded-3xl border border-white/10 bg-white/[0.05] p-8 text-center shadow-2xl sm:p-14">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-orange-500 text-black">
            <Check size={30} strokeWidth={2.5} />
          </div>
          <p className="mt-7 text-xs font-semibold uppercase tracking-[0.25em] text-orange-400">Your perspective, understood</p>
          <h1 className="mt-4 text-4xl font-semibold tracking-tight text-white">You&apos;re ready to explore.</h1>
          <p className="mx-auto mt-5 max-w-md leading-7 text-zinc-400">
            We&apos;ll use your preferences to shape event recommendations and photography guidance around you.
          </p>
          <p className="mt-8 rounded-xl border border-orange-400/20 bg-orange-400/10 px-4 py-3 text-left text-xs leading-5 text-orange-100">
            Demo mode: your preferences are saved to your account in the local development database. Supabase will replace it in the database stage.
          </p>
          <a href="/dashboard" className="mt-8 inline-flex items-center gap-2 rounded-full bg-orange-500 px-6 py-3 font-semibold text-black transition hover:bg-orange-400">
            Go to your dashboard <ArrowRight size={17} />
          </a>
        </section>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#101010] px-5 py-6 sm:px-8 sm:py-10">
      <div className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-6xl flex-col">
        <header className="flex items-center justify-between">
          <a href="/" className="flex items-center gap-2 text-lg font-semibold tracking-tight text-white">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-orange-500 text-black"><Camera size={18} /></span>
            PhotoWalk<span className="text-orange-400">AI</span>
          </a>
          <span className="text-sm text-zinc-500">{session.user?.name} · Step {step + 1} of 5</span>
        </header>

        <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center py-12">
          <div className="mb-12 flex gap-2">
            {[0, 1, 2, 3, 4].map((item) => (
              <div key={item} className={`h-1.5 flex-1 rounded-full transition ${item <= step ? "bg-orange-500" : "bg-white/10"}`} />
            ))}
          </div>

          {step === 0 && (
            <StepShell eyebrow="Let&apos;s find your horizon" title="Where do you want to take your camera?">
              <div className="grid gap-3 sm:grid-cols-2">
                {locations.map((location) => <Choice key={location} label={location} selected={answers.location === location} onClick={() => update("location", location)} icon={<MapPin size={18} />} />)}
              </div>
              {answers.location === "Other" && <input value={answers.customLocation} onChange={(event) => update("customLocation", event.target.value)} placeholder="Tell us your city" className="mt-4 w-full rounded-xl border border-white/15 bg-white/[0.05] px-4 py-3 text-sm text-white outline-none placeholder:text-zinc-600 focus:border-orange-400" />}
            </StepShell>
          )}

          {step === 1 && (
            <StepShell eyebrow="Follow your curiosity" title="What do you love to photograph?" subtitle="Pick as many as you like. We&apos;ll tune your recommendations around them.">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {interests.map((interest) => <Choice key={interest} label={interest} selected={answers.interests.includes(interest)} onClick={() => toggleInterest(interest)} compact />)}
              </div>
            </StepShell>
          )}

          {step === 2 && (
            <StepShell eyebrow="Bring your perspective" title="What equipment do you use?" subtitle="There&apos;s no wrong answer. Great photographs start with the camera you have.">
              <div className="grid gap-3 sm:grid-cols-2">
                {cameraTypes.map((camera) => <Choice key={camera} label={camera} selected={answers.cameraType === camera} onClick={() => update("cameraType", camera)} icon={<Camera size={18} />} />)}
              </div>
              <div className="mt-6 grid gap-3 sm:grid-cols-2">
                <input value={answers.cameraModel} onChange={(event) => update("cameraModel", event.target.value)} placeholder="Camera brand & model (optional)" className="rounded-xl border border-white/15 bg-white/[0.05] px-4 py-3 text-sm text-white outline-none placeholder:text-zinc-600 focus:border-orange-400" />
                <input value={answers.lensDetails} onChange={(event) => update("lensDetails", event.target.value)} placeholder="Lens or extra kit (optional)" className="rounded-xl border border-white/15 bg-white/[0.05] px-4 py-3 text-sm text-white outline-none placeholder:text-zinc-600 focus:border-orange-400" />
              </div>
            </StepShell>
          )}

          {step === 3 && (
            <StepShell eyebrow="Find your rhythm" title="What kind of group feels right?" subtitle="We&apos;ll help you find walks where you can feel comfortable and connected.">
              <div className="grid gap-3 sm:grid-cols-2">
                {groupSizes.map((size) => <Choice key={size} label={size} selected={answers.groupSize === size} onClick={() => update("groupSize", size)} />)}
              </div>
            </StepShell>
          )}

          {step === 4 && (
            <StepShell eyebrow="Every eye starts somewhere" title="How would you describe your experience?" subtitle="This helps our photography mentor meet you at the right level.">
              <div className="grid gap-3 sm:grid-cols-2">
                {experienceLevels.map((level) => <Choice key={level} label={level} selected={answers.experience === level} onClick={() => update("experience", level)} />)}
              </div>
              <div className="mt-8">
                <p className="mb-3 text-sm text-zinc-400">What event budget works for you?</p>
                <div className="flex flex-wrap gap-2">
                  {["Free events", "Paid events", "No preference"].map((budget) => <button key={budget} onClick={() => update("budget", budget)} className={`rounded-full border px-4 py-2 text-sm transition ${answers.budget === budget ? "border-orange-400 bg-orange-500 text-black" : "border-white/15 text-zinc-400 hover:border-white/40"}`}>{budget}</button>)}
                </div>
              </div>
            </StepShell>
          )}

          <div className="mt-12 flex items-center justify-between border-t border-white/10 pt-6">
            <button onClick={() => setStep((current) => current - 1)} disabled={step === 0} className="flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white disabled:invisible"><ArrowLeft size={17} /> Back</button>
            <div className="flex flex-col items-end gap-2">
              {saveError && <p role="alert" className="text-xs text-red-300">{saveError}</p>}
              <button onClick={() => step === 4 ? finishOnboarding() : setStep((current) => current + 1)} disabled={!canContinue || saving} className="flex items-center gap-2 rounded-full bg-orange-500 px-6 py-3 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:cursor-not-allowed disabled:opacity-40">
                {step === 4 ? (saving ? "Saving..." : "Finish profile") : "Continue"} <ArrowRight size={17} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}

function StepShell({
  eyebrow,
  title,
  subtitle,
  children,
}: {
  eyebrow: string;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <section>
      <p className="mb-4 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.25em] text-orange-400"><Sparkles size={14} /> {eyebrow}</p>
      <h1 className="max-w-2xl text-4xl font-semibold leading-tight tracking-tight text-white sm:text-5xl">{title}</h1>
      {subtitle && <p className="mt-4 max-w-xl leading-7 text-zinc-400">{subtitle}</p>}
      <div className="mt-10">{children}</div>
    </section>
  );
}

function Choice({
  label,
  selected,
  onClick,
  icon,
  compact = false,
}: {
  label: string;
  selected: boolean;
  onClick: () => void;
  icon?: React.ReactNode;
  compact?: boolean;
}) {
  return (
    <button onClick={onClick} className={`flex items-center justify-between rounded-2xl border text-left transition ${compact ? "px-4 py-5" : "px-5 py-5"} ${selected ? "border-orange-400 bg-orange-500 text-black" : "border-white/10 bg-white/[0.04] text-zinc-200 hover:border-white/30 hover:bg-white/[0.07]"}`}>
      <span className="flex items-center gap-3 text-sm font-medium">{icon && <span className={selected ? "text-black" : "text-orange-400"}>{icon}</span>}{label}</span>
      {selected && <Check size={18} />}
    </button>
  );
}
