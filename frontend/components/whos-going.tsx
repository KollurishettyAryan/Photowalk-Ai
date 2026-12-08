"use client";

import { useEffect, useState } from "react";
import { Users } from "lucide-react";
import { api, type Attendee, type Attendees } from "@/lib/api";
import { HostAvatar } from "@/components/host-avatar";

const booked = (at?: string) =>
  at ? new Date(at.replace(" ", "T") + (at.includes("Z") || at.includes("+") ? "" : "Z")).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "";

function Person({ p }: { p: Attendee }) {
  return (
    <li className="flex items-center gap-3">
      <HostAvatar name={p.name} src={p.avatar} size="sm" />
      <div className="min-w-0">
        <p className="truncate text-sm">{p.name}</p>
        {p.registered_at && <p className="text-xs text-zinc-500">Booked {booked(p.registered_at)}</p>}
      </div>
    </li>
  );
}

function GuestTable({ people }: { people: Attendee[] }) {
  return (
    <div className="mt-3 overflow-x-auto rounded-xl border border-white/10">
      <table className="w-full text-left text-sm">
        <thead className="bg-white/[0.04] text-xs uppercase text-zinc-400">
          <tr>{["Name", "Email", "Phone", "Device", "Booked"].map((h) => <th key={h} className="whitespace-nowrap px-3 py-2">{h}</th>)}</tr>
        </thead>
        <tbody>
          {people.map((p) => (
            <tr key={p.id} className="border-t border-white/10">
              <td className="px-3 py-2"><span className="flex items-center gap-2"><HostAvatar name={p.name} src={p.avatar} size="sm" />{p.name}</span></td>
              <td className="px-3 py-2">{p.email ? <a href={`mailto:${p.email}`} className="text-orange-300 hover:underline">{p.email}</a> : "-"}</td>
              <td className="whitespace-nowrap px-3 py-2">{p.phone ? <a href={`tel:${p.phone}`} className="text-orange-300 hover:underline">{p.phone}</a> : <span className="text-zinc-500">Not given</span>}</td>
              <td className="px-3 py-2 text-zinc-300">{p.device || <span className="text-zinc-500">Not given</span>}</td>
              <td className="whitespace-nowrap px-3 py-2 text-zinc-400">{booked(p.registered_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Members see first names; the host (and admin) see each guest's contact details, camera and the waitlist.
export function WhosGoing({ eventId, refreshKey }: { eventId: string; refreshKey: unknown }) {
  const [data, setData] = useState<Attendees | null>(null);

  useEffect(() => {
    api.getAttendees(eventId).then(setData).catch(() => setData(null));
  }, [eventId, refreshKey]);

  if (!data) return null;
  const { going, waitlist, waitlist_count, full_view } = data;

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-5">
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <Users size={18} className="text-orange-400" /> Who&apos;s going
        <span className="text-sm font-normal text-zinc-400">{going.length} confirmed{waitlist_count ? ` · ${waitlist_count} on the waitlist` : ""}</span>
      </h2>
      {full_view && <p className="mt-1 text-xs text-zinc-500">Guest contact details are visible only to you as the host and to the PhotoWalk admin. Please use them only for this walk.</p>}
      {going.length === 0 ? (
        <p className="mt-3 text-sm text-zinc-400">No one has booked yet. {full_view ? "Share the walk to get people on board." : "Be the first to join."}</p>
      ) : full_view ? (
        <GuestTable people={going} />
      ) : (
        <ul className="mt-4 grid gap-3 sm:grid-cols-2">{going.map((p) => <Person key={p.id} p={p} />)}</ul>
      )}
      {full_view && waitlist.length > 0 && (
        <>
          <h3 className="mt-5 text-sm font-medium text-zinc-300">Waitlist, in order</h3>
          <GuestTable people={waitlist} />
        </>
      )}
    </section>
  );
}
