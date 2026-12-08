"use client";

import { useEffect, useState } from "react";
import { Calendar, Camera, MapPin, Search, SlidersHorizontal, Users } from "lucide-react";
import { api, type EventItem } from "@/lib/api";
import { walkCategories, walkCities, walkLevels } from "@/lib/sample-walks";
import { AccountNav } from "@/components/account-nav";
import { PhotoFrame } from "@/components/photo-frame";
import { eventPhoto } from "@/lib/photos";

type Sort = "date" | "price-asc" | "price-desc" | "spots";

const selectClass =
  "w-full rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2.5 text-sm text-zinc-100 outline-none transition focus:border-orange-400";

export default function ExplorePage() {
  const [query, setQuery] = useState("");
  const [city, setCity] = useState("");
  const [category, setCategory] = useState("");
  const [level, setLevel] = useState("");
  const [price, setPrice] = useState("");
  const [sort, setSort] = useState<Sort>("date");
  const [results, setResults] = useState<EventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setQuery(params.get("q") ?? "");
    const pick = (value: string | null, options: string[]) => options.find((o) => o.toLowerCase() === value?.toLowerCase()) ?? "";
    setCity(pick(params.get("city"), walkCities));
    setCategory(pick(params.get("style"), walkCategories));
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const timer = setTimeout(() => {
      api
        .listEvents({ q: query.trim(), city, style: category, level, price, sort })
        .then((r) => {
          if (!active) return;
          setResults(r.events);
          setError("");
        })
        .catch((e: unknown) => active && setError(e instanceof Error ? e.message : "Couldn't load walks."))
        .finally(() => active && setLoading(false));
    }, 250);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query, city, category, level, price, sort]);

  const reset = () => {
    setQuery("");
    setCity("");
    setCategory("");
    setLevel("");
    setPrice("");
    setSort("date");
  };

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

      <div className="mx-auto max-w-7xl px-6 py-10 lg:px-10">
        <p className="text-sm text-orange-400">Explore PhotoWalks</p>
        <h1 className="mt-2 text-3xl font-semibold sm:text-4xl">Find your next walk</h1>
        <p className="mt-2 text-sm text-zinc-400">Sample events from the demo database (synthetic data, not real confirmed events).</p>

        <div className="relative mt-6">
          <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-zinc-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by title, area, city or category"
            aria-label="Search walks"
            className="w-full rounded-2xl border border-white/10 bg-white/[0.04] py-3.5 pl-11 pr-4 text-sm outline-none transition focus:border-orange-400"
          />
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-5">
          <select aria-label="City" value={city} onChange={(e) => setCity(e.target.value)} className={selectClass}>
            <option value="">All cities</option>
            {walkCities.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)} className={selectClass}>
            <option value="">All categories</option>
            {walkCategories.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select aria-label="Level" value={level} onChange={(e) => setLevel(e.target.value)} className={selectClass}>
            <option value="">Any level</option>
            {walkLevels.map((l) => <option key={l}>{l}</option>)}
          </select>
          <select aria-label="Price" value={price} onChange={(e) => setPrice(e.target.value)} className={selectClass}>
            <option value="">Free &amp; paid</option>
            <option value="free">Free only</option>
            <option value="paid">Paid only</option>
          </select>
          <select aria-label="Sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)} className={selectClass}>
            <option value="date">Soonest first</option>
            <option value="price-asc">Price: low to high</option>
            <option value="price-desc">Price: high to low</option>
            <option value="spots">Most places left</option>
          </select>
        </div>

        <div className="mt-6 flex items-center justify-between text-sm text-zinc-400">
          <span className="flex items-center gap-2"><SlidersHorizontal size={15} />{loading ? "Loading…" : `${results.length} walk${results.length === 1 ? "" : "s"} found`}</span>
          <button onClick={reset} className="text-orange-400 transition hover:text-orange-300">Clear filters</button>
        </div>

        {error ? (
          <p role="alert" className="mt-8 rounded-2xl border border-red-400/30 bg-red-500/10 p-6 text-sm text-red-200">{error}</p>
        ) : !loading && results.length === 0 ? (
          <div className="mt-8 rounded-2xl border border-white/10 bg-white/[0.03] p-10 text-center">
            <p className="text-lg font-medium">No walks match those filters</p>
            <p className="mt-1 text-sm text-zinc-400">Try a different city or clear a filter.</p>
            <button onClick={reset} className="mt-5 rounded-full bg-orange-500 px-5 py-2 text-sm font-semibold text-black transition hover:bg-orange-400">Reset filters</button>
          </div>
        ) : (
          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {results.map((w, i) => (
              <a key={w.id} href={`/events/${w.id}`} className="block overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03] transition hover:border-white/25">
                <PhotoFrame src={eventPhoto(w)} alt={`${w.title}, ${w.city}`} className="h-36" sizes="(min-width: 1024px) 25vw, (min-width: 640px) 50vw, 100vw" priority={i < 4}>
                  <span className="absolute left-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-xs">{w.style}</span>
                  <span className="absolute right-3 top-3 rounded-full bg-orange-500 px-2.5 py-1 text-xs font-semibold text-black">{w.fee === 0 ? "Free" : `₹${w.fee}`}</span>
                </PhotoFrame>
                <div className="space-y-2 p-4">
                  <h3 className="font-semibold">{w.title}</h3>
                  <p className="flex items-center gap-1.5 text-xs text-zinc-400"><MapPin size={13} />{w.location}, {w.city}</p>
                  <p className="flex items-center gap-1.5 text-xs text-zinc-400"><Calendar size={13} />{new Date(w.date).toLocaleDateString("en-IN", { day: "numeric", month: "short" })} · {w.start_time}</p>
                  <div className="flex items-center justify-between pt-1 text-xs">
                    <span className="rounded-full border border-white/15 px-2.5 py-1 text-zinc-300">{w.level}</span>
                    <span className="flex items-center gap-1 text-zinc-400"><Users size={13} />{w.spots_left} places</span>
                  </div>
                </div>
              </a>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
