"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, Bot, Camera, Info, Send, User } from "lucide-react";
import { useSession } from "@/hooks/use-session";
import { api, ApiError, CHAT_STORAGE_PREFIX, type AskResult } from "@/lib/api";

type Message = { role: "user" | "assistant"; text: string; links?: { href: string; label: string }[]; eventId?: number; pendingEventId?: number };

const welcomeMessage: Message = {
  role: "assistant",
  text: "Hi! I'm your PhotoWalk assistant. Ask about gear, technique, finding a walk, or drafting an event.",
};

function isStoredMessage(value: unknown): value is Message {
  if (typeof value !== "object" || value === null) return false;
  const message = value as Record<string, unknown>;
  const linksValid =
    message.links === undefined ||
    (Array.isArray(message.links) &&
      message.links.every((link) => typeof link === "object" && link !== null &&
        "href" in link && typeof link.href === "string" &&
        "label" in link && typeof link.label === "string"));
  const idsValid =
    (message.eventId === undefined || typeof message.eventId === "number") &&
    (message.pendingEventId === undefined || typeof message.pendingEventId === "number");
  return (
    (message.role === "user" || message.role === "assistant") &&
    typeof message.text === "string" &&
    linksValid &&
    idsValid
  );
}

const storageKey = (userId: number) => `${CHAT_STORAGE_PREFIX}${userId}`;

const suggestions = [
  "Find beginner street walks this weekend",
  "What should I carry for a night walk?",
  "I want to organize a street walk in Bangalore for 12 people, free",
  "How do I shoot street photos politely?",
];

function linksFor(result: AskResult): { href: string; label: string }[] {
  const focus = result.data.focus_event_id;
  if (result.data.booking) return [{ href: "/bookings", label: "View my bookings" }];
  if (result.intent === "discover") {
    return (result.data.discovery?.recommendations ?? []).slice(0, 3).map((r) => ({ href: `/events/${r.event.id}`, label: r.event.title }));
  }
  if (result.intent === "plan_event") return [{ href: "/create-event", label: "Review and approve on Create Event" }];
  if ((result.intent === "register" || result.intent === "event_qa") && focus) return [{ href: `/events/${focus}`, label: "Open the event page" }];
  return [];
}

function Chat() {
  const session = useSession();
  const params = useSearchParams();
  const eventId = params.get("event");
  const [messages, setMessages] = useState<Message[]>([welcomeMessage]);
  const [restoredUserId, setRestoredUserId] = useState<number | null>(null);
  const [storageNotice, setStorageNotice] = useState("");
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const seeded = useRef(false);
  const userId = session.user?.id;

  useEffect(() => {
    if (session.loading || userId === undefined) return;
    const key = storageKey(userId);
    let restored = [welcomeMessage];
    let notice = "";
    try {
      const saved = sessionStorage.getItem(key);
      if (saved) {
        const parsed: unknown = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0 && parsed.every(isStoredMessage)) {
          restored = parsed;
        } else {
          throw new Error("Saved conversation has an invalid format");
        }
      }
    } catch {
      sessionStorage.removeItem(key);
      notice = "Your previous conversation couldn't be restored, so it was cleared.";
    }
    seeded.current = restored.length > 1;
    setMessages(restored);
    setStorageNotice(notice);
    setRestoredUserId(userId);
  }, [session.loading, userId]);

  useEffect(() => {
    if (userId === undefined || restoredUserId !== userId) return;
    try {
      sessionStorage.setItem(storageKey(userId), JSON.stringify(messages));
    } catch {
      setStorageNotice("This conversation couldn't be saved in this browser tab.");
    }
  }, [messages, restoredUserId, userId]);

  const send = async (text: string) => {
    const clean = text.trim();
    if (!clean || thinking) return;
    setMessages((m) => [...m, { role: "user", text: clean }]);
    setInput("");
    setThinking(true);
    // The walk we're currently talking about, and any booking the assistant is waiting on a yes/no for.
    const last = messages[messages.length - 1];
    const focus = [...messages].reverse().find((m) => m.eventId)?.eventId ?? eventId;
    const pending = last?.role === "assistant" ? last.pendingEventId ?? null : null;
    try {
      const result = await api.ask(clean, focus, pending);
      setMessages((m) => [...m, {
        role: "assistant",
        text: result.reply,
        links: linksFor(result),
        eventId: result.data.focus_event_id ?? undefined,
        pendingEventId: result.data.pending_event_id ?? undefined,
      }]);
    } catch (e) {
      const text = e instanceof ApiError && e.status === 401 ? "Please log in to use the assistant." : e instanceof Error ? e.message : "Something went wrong.";
      setMessages((m) => [...m, { role: "assistant", text }]);
    } finally {
      setThinking(false);
    }
  };

  useEffect(() => {
    const q = params.get("q");
    if (!session.loading && userId !== undefined && restoredUserId === userId && q && !seeded.current) {
      seeded.current = true;
      send(q);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session.loading, params, restoredUserId, userId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, thinking]);

  if (session.loading || userId === undefined || restoredUserId !== userId) {
    return <main className="min-h-screen bg-[#0b0b0d]" />;
  }

  return (
    <main className="flex min-h-screen flex-col bg-[#0b0b0d] text-zinc-100">
      <nav className="border-b border-white/10">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 lg:px-10">
          <a href="/" className="flex items-center gap-2 font-semibold">
            <Camera size={20} className="text-orange-400" /> PhotoWalk
            <span className="rounded bg-orange-500 px-1.5 text-xs font-bold text-black">AI</span>
          </a>
          <a href="/dashboard" className="text-sm text-zinc-400 transition hover:text-white">Dashboard</a>
        </div>
      </nav>

      <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-6 py-8">
        <a href="/dashboard" className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><ArrowLeft size={15} /> Back to dashboard</a>
        <h1 className="mt-5 flex items-center gap-2 text-2xl font-semibold"><Bot className="text-orange-400" /> AI assistant</h1>
        <p className="mt-2 flex items-start gap-2 text-sm text-zinc-400">
          <Info size={16} className="mt-0.5 shrink-0 text-orange-400" />
          Ask about walks, camera advice or planning an event. I only book a spot after you confirm it, and nothing is published from chat.
        </p>
        {storageNotice && <p role="status" className="mt-3 text-xs text-yellow-200">{storageNotice}</p>}

        <div className="mt-6 flex-1 space-y-4 overflow-y-auto" aria-live="polite">
          {messages.map((m, i) => (
            <div key={i} className={`flex gap-3 ${m.role === "user" ? "justify-end" : ""}`}>
              {m.role === "assistant" && <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-orange-500/20 text-orange-300"><Bot size={16} /></div>}
              <div className="max-w-[80%]">
                <div className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${m.role === "user" ? "bg-orange-500 text-black" : "border border-white/10 bg-white/[0.04] text-zinc-200"}`}>{m.text}</div>
                {m.links && m.links.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {m.links.map((l) => <a key={l.href} href={l.href} className="rounded-full border border-orange-400/40 px-3 py-1 text-xs text-orange-200 transition hover:bg-orange-500/10">{l.label}</a>)}
                  </div>
                )}
                {i === messages.length - 1 && m.pendingEventId && !thinking && (
                  <div className="mt-2 flex gap-2">
                    <button onClick={() => send("Yes, confirm my booking")} className="rounded-full bg-orange-500 px-4 py-1.5 text-xs font-semibold text-black transition hover:bg-orange-400">Confirm booking</button>
                    <button onClick={() => send("No, not now")} className="rounded-full border border-white/15 px-4 py-1.5 text-xs text-zinc-300 transition hover:border-orange-400">Not now</button>
                  </div>
                )}
              </div>
              {m.role === "user" && <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white/10"><User size={16} /></div>}
            </div>
          ))}
          {thinking && <p className="pl-11 text-sm text-zinc-500">Thinking…</p>}
          <div ref={endRef} />
        </div>

        {messages.length <= 1 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {suggestions.map((s) => (
              <button key={s} onClick={() => send(s)} className="rounded-full border border-white/15 px-4 py-2 text-xs text-zinc-300 transition hover:border-orange-400">{s}</button>
            ))}
          </div>
        )}

        <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="mt-4 flex gap-2 rounded-2xl border border-white/10 bg-white/[0.04] p-2">
          <input aria-label="Message" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask about gear, technique or walks" className="min-w-0 flex-1 bg-transparent px-3 py-2 text-sm outline-none placeholder:text-zinc-600" />
          <button type="submit" disabled={!input.trim() || thinking} className="flex items-center gap-2 rounded-xl bg-orange-500 px-4 py-2 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-50"><Send size={15} /> Send</button>
        </form>
      </div>
    </main>
  );
}

export default function AssistantPage() {
  return (
    <Suspense fallback={<main className="min-h-screen bg-[#0b0b0d]" />}>
      <Chat />
    </Suspense>
  );
}
