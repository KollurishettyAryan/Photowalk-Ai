"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Phone, ScrollText, Sparkles, X } from "lucide-react";
import type { EventMatch } from "@/lib/api";

type Props = {
  title: string;
  match: EventMatch | null;
  error: string;
  waitlisted: boolean;
  confirming: boolean;
  savedPhone: string;
  onConfirm: (phone: string) => void;
  onClose: () => void;
};

const validPhone = (p: string) => /^\+?\d{10,15}$/.test(p.replace(/[\s\-().]/g, ""));

function ScoreRing({ score }: { score: number }) {
  const r = 34;
  const circumference = 2 * Math.PI * r;
  const color = score >= 75 ? "#22c55e" : score >= 55 ? "#f97316" : score >= 35 ? "#eab308" : "#ef4444";
  return (
    <div className="relative h-24 w-24 shrink-0">
      <svg viewBox="0 0 80 80" className="h-full w-full -rotate-90">
        <circle cx="40" cy="40" r={r} fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth="7" />
        <circle cx="40" cy="40" r={r} fill="none" stroke={color} strokeWidth="7" strokeLinecap="round" strokeDasharray={circumference} strokeDashoffset={circumference * (1 - score / 100)} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-2xl font-semibold">{score}%</span>
        <span className="text-[10px] uppercase tracking-wide text-zinc-400">match</span>
      </div>
    </div>
  );
}

// Shown after "Reserve a spot": the AI's fit check and the host's rules, which must be accepted before booking.
export function MatchDialog({ title, match, error, waitlisted, confirming, savedPhone, onConfirm, onClose }: Props) {
  const [agreed, setAgreed] = useState(false);
  const [phone, setPhone] = useState(savedPhone);
  const phoneOk = validPhone(phone);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-labelledby="match-title" onClick={(e) => e.stopPropagation()} className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl border border-white/10 bg-[#121215] p-6 text-zinc-100 shadow-2xl">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-orange-400"><Sparkles size={14} /> AI match check</p>
            <h2 id="match-title" className="mt-1 text-xl font-semibold">{title}</h2>
          </div>
          <button onClick={onClose} aria-label="Close" className="rounded-full p-1 text-zinc-400 transition hover:bg-white/10 hover:text-white"><X size={18} /></button>
        </div>

        {!match && !error && (
          <div className="mt-8 flex flex-col items-center gap-3 py-8 text-sm text-zinc-400" role="status">
            <span className="h-8 w-8 animate-spin rounded-full border-2 border-orange-400 border-t-transparent" />
            Analysing this walk against your profile…
          </div>
        )}

        {error && <p role="alert" className="mt-6 rounded-xl border border-red-400/30 bg-red-500/10 p-3 text-sm text-red-300">{error}</p>}

        {match && (
          <>
            <div className="mt-6 flex items-center gap-5 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <ScoreRing score={match.score} />
              <div>
                <p className="text-lg font-semibold">{match.verdict}</p>
                <p className="mt-1 text-sm leading-relaxed text-zinc-300">{match.summary}</p>
              </div>
            </div>

            {match.strengths.length > 0 && (
              <section className="mt-5">
                <h3 className="text-sm font-medium text-zinc-200">Why it suits you</h3>
                <ul className="mt-2 space-y-1.5 text-sm text-zinc-300">
                  {match.strengths.map((s) => <li key={s} className="flex gap-2"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-green-400" />{s}</li>)}
                </ul>
              </section>
            )}

            {match.considerations.length > 0 && (
              <section className="mt-5">
                <h3 className="text-sm font-medium text-zinc-200">Worth knowing</h3>
                <ul className="mt-2 space-y-1.5 text-sm text-zinc-300">
                  {match.considerations.map((s) => <li key={s} className="flex gap-2"><AlertCircle size={16} className="mt-0.5 shrink-0 text-amber-400" />{s}</li>)}
                </ul>
              </section>
            )}

            <section className="mt-5 rounded-2xl border border-orange-400/20 bg-orange-500/[0.05] p-4">
              <h3 className="flex items-center gap-2 text-sm font-medium text-orange-200"><ScrollText size={16} /> Host guidelines</h3>
              <ol className="mt-2 list-inside list-decimal space-y-1.5 text-sm text-zinc-300">
                {match.guidelines.map((g) => <li key={g}>{g}</li>)}
              </ol>
            </section>

            <label className="mt-5 flex cursor-pointer items-start gap-2 text-sm text-zinc-300">
              <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="mt-0.5 h-4 w-4 accent-orange-500" />
              I&apos;ve read the host guidelines and agree to follow them.
            </label>
            {waitlisted && <p className="mt-3 text-xs text-zinc-400">This walk is full. Confirming adds you to the waitlist.</p>}
          </>
        )}

        {(match || error) && (
          <label className="mt-5 block">
            <span className="flex items-center gap-1.5 text-sm text-zinc-200"><Phone size={14} className="text-orange-400" /> Phone number</span>
            <input type="tel" inputMode="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="e.g. 98765 43210"
              className="mt-1.5 w-full rounded-xl border border-white/15 bg-white/[0.05] px-3 py-2.5 text-sm outline-none focus:border-orange-400" />
            <span className={`mt-1 block text-xs ${phone && !phoneOk ? "text-red-400" : "text-zinc-500"}`}>
              {phone && !phoneOk ? "Enter 10 to 15 digits, optionally starting with +." : "Shared only with the host so they can reach you on the day. We'll remember it for next time."}
            </span>
          </label>
        )}

        <div className="mt-6 flex gap-3">
          <button onClick={onClose} className="flex-1 rounded-full border border-white/15 py-3 text-sm font-medium transition hover:bg-white/5">Not now</button>
          <button onClick={() => onConfirm(phone)} disabled={confirming || !phoneOk || (match ? !agreed : !error)} className="flex-1 rounded-full bg-orange-500 py-3 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-50">
            {confirming ? "Confirming…" : waitlisted ? "Join waitlist" : "Confirm my spot"}
          </button>
        </div>
        {match && <p className="mt-3 text-center text-[11px] text-zinc-500">Match by the {match.agent}{match.summary_source === "ai" ? " (AI summary)" : ""}, based on your profile.</p>}
      </div>
    </div>
  );
}
