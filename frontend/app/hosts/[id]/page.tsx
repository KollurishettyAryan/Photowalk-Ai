"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { ArrowLeft, Camera, MapPin, Pencil } from "lucide-react";
import { api, ApiError, type HostProfile } from "@/lib/api";
import { AccountNav } from "@/components/account-nav";
import { HostAvatar } from "@/components/host-avatar";
import { HostStats } from "@/components/host-stats";
import { HostedWalks } from "@/components/hosted-walks";
import { useOptionalUser } from "@/hooks/use-optional-user";

export default function HostProfilePage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useOptionalUser();
  const [host, setHost] = useState<HostProfile | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "missing" | "error">("loading");

  useEffect(() => {
    api
      .getHost(id)
      .then((h) => {
        setHost(h);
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
        <a href="/explore" className="inline-flex items-center gap-2 text-sm text-zinc-400 transition hover:text-white"><ArrowLeft size={15} /> Back to Explore</a>

        {state === "loading" && <p className="mt-8 text-sm text-zinc-500">Loading…</p>}
        {(state === "missing" || state === "error") && (
          <div className="mt-8 rounded-2xl border border-white/10 bg-white/[0.03] p-10 text-center">
            <p className="text-lg font-medium">{state === "missing" ? "We couldn't find that host" : "Couldn't load this profile"}</p>
            <a href="/explore" className="mt-5 inline-block rounded-full bg-orange-500 px-5 py-2 text-sm font-semibold text-black">Browse walks</a>
          </div>
        )}

        {state === "ready" && host && (
          <>
            <section className="mt-6 flex flex-wrap items-center gap-5 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
              <HostAvatar name={host.name} src={host.avatar} size="lg" />
              <div className="min-w-0 flex-1">
                <p className="text-xs uppercase tracking-wide text-orange-400">PhotoWalk host</p>
                <h1 className="mt-1 text-3xl font-semibold">{host.name}</h1>
                <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-zinc-400">
                  {host.city && <span className="flex items-center gap-1"><MapPin size={14} />{host.city}</span>}
                  <span>Member since {new Date(host.member_since).toLocaleDateString("en-IN", { month: "short", year: "numeric" })}</span>
                </p>
              </div>
              {user?.id === host.id && (
                <a href="/profile" className="inline-flex items-center gap-1.5 rounded-full border border-white/15 px-4 py-2 text-xs text-zinc-300 transition hover:border-orange-400"><Pencil size={13} /> Edit profile</a>
              )}
            </section>

            <div className="mt-6"><HostStats stats={host.stats} /></div>
            <div className="mt-10"><HostedWalks upcoming={host.upcoming} past={host.past} owner={host.name} editable={user?.id === host.id} /></div>
          </>
        )}
      </div>
    </main>
  );
}
