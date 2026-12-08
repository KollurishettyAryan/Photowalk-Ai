import { Calendar, MapPin, Pencil, Users } from "lucide-react";
import type { EventItem } from "@/lib/api";
import { eventPhoto } from "@/lib/photos";
import { PhotoFrame } from "@/components/photo-frame";

const day = (iso: string, year = false) =>
  new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}) });

export function HostedWalks({ upcoming, past, owner, editable = false }: { upcoming: EventItem[]; past: EventItem[]; owner: string; editable?: boolean }) {
  return (
    <div className="space-y-8">
      <section>
        <h2 className="text-lg font-semibold">Upcoming walks <span className="text-sm font-normal text-zinc-500">({upcoming.length})</span></h2>
        {upcoming.length === 0 ? (
          <p className="mt-3 text-sm text-zinc-500">{owner === "You" ? "You have" : `${owner} has`} no upcoming walks right now.</p>
        ) : (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {upcoming.map((w) => (
              <div key={w.id} className="relative">
              <a href={`/events/${w.id}`} className="block overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03] transition hover:border-white/25">
                <PhotoFrame src={eventPhoto(w)} alt={`${w.title}, ${w.city}`} className="h-32" sizes="(min-width: 1024px) 30vw, (min-width: 640px) 50vw, 100vw">
                  <span className="absolute left-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-xs">{w.style}</span>
                  <span className="absolute right-3 top-3 rounded-full bg-orange-500 px-2.5 py-1 text-xs font-semibold text-black">{w.fee === 0 ? "Free" : `₹${w.fee}`}</span>
                </PhotoFrame>
                <div className="space-y-1.5 p-4">
                  <h3 className="font-semibold">{w.title}</h3>
                  <p className="flex items-center gap-1.5 text-xs text-zinc-400"><MapPin size={13} />{w.location}, {w.city}</p>
                  <p className="flex items-center gap-1.5 text-xs text-zinc-400"><Calendar size={13} />{day(w.date)} · {w.start_time}</p>
                </div>
              </a>
              {editable && (
                <a href={`/create-event?edit=${w.id}`} aria-label={`Edit ${w.title}`} className="absolute bottom-3 right-3 inline-flex items-center gap-1 rounded-full border border-white/15 bg-black/60 px-3 py-1 text-xs text-zinc-200 transition hover:border-orange-400">
                  <Pencil size={12} /> Edit
                </a>
              )}
              </div>
            ))}
          </div>
        )}
      </section>
      <section>
        <h2 className="text-lg font-semibold">Past walks <span className="text-sm font-normal text-zinc-500">({past.length})</span></h2>
        {past.length === 0 ? (
          <p className="mt-3 text-sm text-zinc-500">No completed walks yet.</p>
        ) : (
          <ul className="mt-3 divide-y divide-white/10 rounded-2xl border border-white/10 bg-white/[0.03]">
            {past.map((w) => (
              <li key={w.id}>
                <a href={`/events/${w.id}`} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm transition hover:bg-white/[0.03]">
                  <span>
                    <span className="font-medium">{w.title}</span>
                    <span className="ml-2 text-xs text-zinc-500">{w.style} · {w.city} · {day(w.date, true)}</span>
                  </span>
                  <span className="flex items-center gap-1 text-xs text-zinc-400"><Users size={13} />{w.capacity - w.spots_left} of {w.capacity} attended</span>
                </a>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
