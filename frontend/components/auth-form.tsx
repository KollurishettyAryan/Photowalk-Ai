"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Camera, Loader2 } from "lucide-react";
import { api, tokenStore } from "@/lib/api";

type Mode = "login" | "signup";

// Where to return after login, e.g. the event the user wanted to reserve. Only same-site paths are allowed.
function safeNext(): string | null {
  const next = new URLSearchParams(window.location.search).get("next");
  return next && next.startsWith("/") && !next.startsWith("//") ? next : null;
}

const copy = {
  login: {
    eyebrow: "Welcome back",
    title: "Pick up where you left off.",
    cta: "Log in",
    switchText: "New to PhotoWalk?",
    switchLink: "/signup",
    switchLabel: "Create an account",
  },
  signup: {
    eyebrow: "Join the community",
    title: "Your next frame starts here.",
    cta: "Create account",
    switchText: "Already have an account?",
    switchLink: "/login",
    switchLabel: "Log in",
  },
};

export function AuthForm({ mode }: { mode: Mode }) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const text = copy[mode];

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    if (mode === "signup" && name.trim().length < 2) return setError("Please enter your name");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) return setError("Enter a valid email address");
    if (mode === "signup" && password.length < 8) return setError("Password must be at least 8 characters");
    if (!password) return setError("Enter your password");
    if (mode === "signup" && password !== confirm) return setError("Passwords do not match");

    setSubmitting(true);
    try {
      const result =
        mode === "signup"
          ? await api.signup(name.trim(), email.trim(), password)
          : await api.login(email.trim(), password);
      tokenStore.set(result.token);
      router.replace(result.user.role === "admin" ? "/admin" : result.onboarding_completed ? safeNext() ?? "/dashboard" : "/onboarding");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
      setSubmitting(false);
    }
  };

  const fieldClass =
    "w-full rounded-xl border border-white/15 bg-white/[0.05] px-4 py-3 text-sm text-white outline-none placeholder:text-zinc-600 focus:border-orange-400";

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#101010] px-6 py-10">
      <div className="w-full max-w-md">
        <a href="/" className="mb-10 flex items-center justify-center gap-2 text-lg font-semibold tracking-tight text-white">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-orange-500 text-black"><Camera size={18} /></span>
          PhotoWalk<span className="text-orange-400">AI</span>
        </a>
        <form onSubmit={submit} noValidate className="rounded-3xl border border-white/10 bg-white/[0.05] p-8 shadow-2xl">
          <p className="text-xs font-semibold uppercase tracking-[0.25em] text-orange-400">{text.eyebrow}</p>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-white">{text.title}</h1>
          <div className="mt-8 space-y-4">
            {mode === "signup" && (
              <label className="block">
                <span className="mb-2 block text-sm text-zinc-400">Full name</span>
                <input value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" placeholder="Asha Rao" className={fieldClass} />
              </label>
            )}
            <label className="block">
              <span className="mb-2 block text-sm text-zinc-400">Email</span>
              <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" placeholder="you@example.com" className={fieldClass} />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm text-zinc-400">Password</span>
              <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={mode === "signup" ? "new-password" : "current-password"} placeholder={mode === "signup" ? "At least 8 characters" : "Your password"} className={fieldClass} />
            </label>
            {mode === "signup" && (
              <label className="block">
                <span className="mb-2 block text-sm text-zinc-400">Re-enter password</span>
                <input type="password" value={confirm} onChange={(event) => setConfirm(event.target.value)} autoComplete="new-password" placeholder="Type the same password again" className={fieldClass} />
              </label>
            )}
          </div>
          {error && <p role="alert" className="mt-5 rounded-xl border border-red-400/30 bg-red-400/10 px-4 py-3 text-sm text-red-200">{error}</p>}
          <button type="submit" disabled={submitting} className="mt-7 flex w-full items-center justify-center gap-2 rounded-full bg-orange-500 px-6 py-3.5 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-60">
            {submitting && <Loader2 size={16} className="animate-spin" />} {text.cta}
          </button>
          <p className="mt-6 text-center text-sm text-zinc-500">
            {text.switchText} <a href={text.switchLink} className="font-medium text-orange-400 hover:underline">{text.switchLabel}</a>
          </p>
        </form>
        <p className="mt-6 text-center text-xs text-zinc-600">Demo mode: accounts are stored in a local development database.</p>
      </div>
    </main>
  );
}
