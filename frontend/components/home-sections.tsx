"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { ArrowUpRight, ChevronRight, MapPin, Menu, Search, X } from "lucide-react";
import { api, type EventItem } from "@/lib/api";
import { walkCities } from "@/lib/sample-walks";
import { PhotoFrame } from "@/components/photo-frame";
import { eventPhoto, stylePhotos } from "@/lib/photos";

const shortDate = (date: string) =>
  new Date(`${date}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });

const placesLeft = (n: number) => (n > 0 ? `${n} place${n === 1 ? "" : "s"} left` : "Full, join the waitlist");

function useUpcoming(filters: { city?: string; q?: string; limit: number }, enabled = true) {
  const key = `${filters.city ?? ""}|${filters.q ?? ""}|${filters.limit}`;
  const [result, setResult] = useState<{ key: string; walks: EventItem[] | null; error: boolean } | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    api
      .listEvents({ city: filters.city, q: filters.q, sort: "date", limit: String(filters.limit) })
      .then((r) => active && setResult({ key, walks: r.events, error: false }))
      .catch(() => active && setResult({ key, walks: null, error: true }));
    return () => {
      active = false;
    };
  }, [key, filters.city, filters.q, filters.limit, enabled]);
  const current = result?.key === key ? result : null;
  return { walks: current?.walks ?? null, error: current?.error ?? false };
}

export function HeroSearch() {
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState<string | null>(null);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    setSearch(query.trim());
  };
  return (
    <>
    {search !== null ? (
      <WalksDialog
        eyebrow="Search results"
        title={search ? <>Walks matching &ldquo;{search}&rdquo;</> : "All upcoming walks"}
        filters={{ q: search, limit: 6 }}
        onClose={() => setSearch(null)}
        empty={
          <>
            <p className="font-medium text-white">No upcoming walks match &ldquo;{search}&rdquo;</p>
            <p className="mt-1 text-sm text-zinc-400">Try a city, a place or a style like Street or Nature.</p>
          </>
        }
        moreHref={search ? `/explore?q=${encodeURIComponent(search)}` : "/explore"}
        moreLabel="See all results in Explore"
      />
    ) : null}
    <form onSubmit={submit} role="search" className="mt-9 flex max-w-xl flex-col gap-3 rounded-2xl border border-white/10 bg-white/[0.07] p-2 shadow-2xl shadow-black/30 sm:flex-row">
      <label className="flex flex-1 items-center gap-3 px-3 py-2">
        <Search size={20} className="shrink-0 text-orange-400" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search walks, cities or styles"
          aria-label="Search walks, cities or styles"
          className="w-full bg-transparent text-sm text-zinc-100 outline-none placeholder:text-zinc-400"
        />
      </label>
      <button type="submit" className="rounded-xl bg-orange-500 px-6 py-3 text-center text-sm font-semibold text-black transition hover:bg-orange-400">
        Find a walk
      </button>
    </form>
    </>
  );
}

function WalkCard({ walk, compact = false }: { walk: EventItem; compact?: boolean }) {
  return (
    <a href={`/events/${walk.id}`} className="group block overflow-hidden rounded-2xl border border-white/10 bg-white/[0.04] transition hover:-translate-y-1 hover:border-orange-400/40">
      <PhotoFrame src={eventPhoto(walk)} alt={`${walk.title}, ${walk.location}, ${walk.city}`} className={compact ? "h-36" : "h-64"} sizes="(min-width: 768px) 33vw, 100vw">
        <span className="absolute left-4 top-4 rounded-full bg-black/50 px-3 py-1.5 text-xs text-white backdrop-blur">{shortDate(walk.date)}</span>
        <span className="absolute bottom-4 left-4 flex items-center gap-1.5 text-xs text-white"><MapPin size={13} /> {walk.location}, {walk.city}</span>
      </PhotoFrame>
      <div className={compact ? "p-4" : "p-5"}>
        <h3 className={`${compact ? "text-base" : "text-xl"} font-medium text-white`}>{walk.title}</h3>
        <p className="mt-2 text-sm text-zinc-400">{walk.style} · {walk.level} · {walk.fee === 0 ? "Free" : `₹${walk.fee}`}</p>
        <div className="mt-4 flex items-center justify-between border-t border-white/10 pt-4 text-xs text-zinc-500">
          <span>{placesLeft(walk.spots_left)}</span>
          <span className="flex items-center gap-1 text-zinc-300 transition group-hover:text-orange-400">Details <ChevronRight size={14} /></span>
        </div>
      </div>
    </a>
  );
}

function CardSkeletons({ count, height }: { count: number; height: string }) {
  return (
    <>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className={`${height} animate-pulse rounded-2xl border border-white/10 bg-white/[0.04]`} />
      ))}
    </>
  );
}

export function FeaturedWalks() {
  const { walks, error } = useUpcoming({ limit: 3 });
  return (
    <section id="walks" className="mx-auto max-w-7xl px-6 pb-24 pt-14 lg:px-10">
      <div className="mb-10 flex items-end justify-between gap-6">
        <div>
          <p className="mb-3 text-xs font-semibold uppercase tracking-[0.25em] text-orange-400">Curated for you</p>
          <h2 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">Find your next frame</h2>
        </div>
        <a href="/explore" className="flex items-center gap-2 text-sm text-zinc-300 transition hover:text-orange-400">View all walks <ArrowUpRight size={16} /></a>
      </div>
      {error ? (
        <p role="alert" className="rounded-2xl border border-red-400/30 bg-red-500/10 p-6 text-sm text-red-200">Couldn&apos;t load walks right now. Please try again in a moment.</p>
      ) : walks && walks.length === 0 ? (
        <p className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 text-sm text-zinc-400">No upcoming walks yet. Check back soon.</p>
      ) : (
        <div className="grid gap-5 md:grid-cols-3">
          {walks ? walks.map((w) => <WalkCard key={w.id} walk={w} />) : <CardSkeletons count={3} height="h-[380px]" />}
        </div>
      )}
    </section>
  );
}

function WalksDialog({
  eyebrow,
  title,
  filters,
  empty,
  moreHref,
  moreLabel,
  onClose,
}: {
  eyebrow: string;
  title: ReactNode;
  filters: { city?: string; q?: string; limit: number };
  empty: ReactNode;
  moreHref: string;
  moreLabel: string;
  onClose: () => void;
}) {
  const { walks, error } = useUpcoming(filters);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="walks-dialog-title"
        className="max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-3xl border border-white/10 bg-[#151515] p-6 text-left shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.25em] text-orange-400">{eyebrow}</p>
            <h3 id="walks-dialog-title" className="mt-2 text-2xl font-semibold text-white">{title}</h3>
          </div>
          <button onClick={onClose} aria-label="Close" className="rounded-full border border-white/15 p-2 text-zinc-300 transition hover:border-orange-400 hover:text-white">
            <X size={18} />
          </button>
        </div>
        <div className="mt-6">
          {error ? (
            <p role="alert" className="rounded-2xl border border-red-400/30 bg-red-500/10 p-5 text-sm text-red-200">Couldn&apos;t load walks right now. Please try again.</p>
          ) : walks && walks.length === 0 ? (
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 text-center">{empty}</div>
          ) : (
            <div className="grid gap-4 md:grid-cols-3">
              {walks ? walks.map((w) => <WalkCard key={w.id} walk={w} compact />) : <CardSkeletons count={3} height="h-64" />}
            </div>
          )}
        </div>
        {walks && walks.length > 0 ? (
          <a href={moreHref} className="mt-6 inline-flex items-center gap-2 text-sm text-orange-400 transition hover:text-orange-300">
            {moreLabel} <ArrowUpRight size={16} />
          </a>
        ) : null}
      </div>
    </div>,
    document.body,
  );
}

function CityDialog({ city, onClose }: { city: string; onClose: () => void }) {
  return (
    <WalksDialog
      eyebrow={`Upcoming in ${city}`}
      title={`Next walks in ${city}`}
      filters={{ city, limit: 3 }}
      onClose={onClose}
      empty={
        <>
          <p className="font-medium text-white">No upcoming walks in {city} yet</p>
          <p className="mt-1 text-sm text-zinc-400">Why not host the first one?</p>
          <a href="/create-event" className="mt-4 inline-block rounded-full bg-orange-500 px-5 py-2 text-sm font-semibold text-black transition hover:bg-orange-400">Host a walk</a>
        </>
      }
      moreHref={`/explore?city=${encodeURIComponent(city)}`}
      moreLabel={`See all walks in ${city}`}
    />
  );
}

export function CityPicker() {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <>
      <div className="mt-10 flex flex-wrap gap-3">
        {walkCities.map((city) => (
          <button
            key={city}
            onClick={() => setOpen(city)}
            aria-haspopup="dialog"
            className={`rounded-full border px-5 py-3 text-sm transition ${open === city ? "border-orange-400 bg-orange-500 text-black" : "border-white/15 text-zinc-300 hover:border-orange-400/60 hover:text-white"}`}
          >
            {city}
          </button>
        ))}
        <a href="/create-event" className="rounded-full border border-dashed border-white/20 px-5 py-3 text-sm text-zinc-500 transition hover:border-orange-400 hover:text-orange-400">Host a walk in your city +</a>
      </div>
      {open ? <CityDialog city={open} onClose={() => setOpen(null)} /> : null}
    </>
  );
}

const styles = ["Street", "Nature", "Architecture", "Portrait"];

export function StyleGrid() {
  const { walks } = useUpcoming({ limit: 100 });
  const count = (style: string) => {
    if (!walks) return "";
    const n = walks.filter((w) => w.style === style).length;
    return n ? `${n} upcoming walk${n === 1 ? "" : "s"}` : "No walks yet";
  };
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {styles.map((name) => (
        <a key={name} href={`/explore?style=${encodeURIComponent(name)}`} className="block rounded-2xl transition hover:-translate-y-1">
          <PhotoFrame src={stylePhotos[name]} alt={`${name} photography`} className="category-card h-52 rounded-2xl" sizes="(min-width: 1024px) 25vw, (min-width: 640px) 50vw, 100vw">
            <div className="absolute bottom-5 left-5">
              <p className="text-xl font-medium text-white">{name}</p>
              <p className="mt-1 h-5 text-sm text-white/70">{count(name)}</p>
            </div>
          </PhotoFrame>
        </a>
      ))}
    </div>
  );
}

export function MobileMenu() {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative md:hidden">
      <button aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setOpen(!open)} className="rounded-full border border-white/15 p-2 text-zinc-200">
        {open ? <X size={20} /> : <Menu size={20} />}
      </button>
      {open ? (
        <div className="absolute right-0 mt-2 flex w-48 flex-col rounded-2xl border border-white/10 bg-[#151515] p-2 text-sm text-zinc-200 shadow-2xl">
          {[
            ["/explore", "Explore walks"],
            ["#how-it-works", "How it works"],
            ["#cities", "Cities"],
            ["/dashboard", "Dashboard"],
            ["/login", "Log in"],
          ].map(([href, label]) => (
            <a key={href} href={href} onClick={() => setOpen(false)} className="rounded-xl px-3 py-2 transition hover:bg-white/10">{label}</a>
          ))}
        </div>
      ) : null}
    </div>
  );
}
