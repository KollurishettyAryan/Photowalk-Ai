"use client";

import { useOptionalUser } from "@/hooks/use-optional-user";

// Shows Log in / Sign up to visitors, and the account (with Log out) to signed-in users.
export function AccountNav() {
  const { user, logout } = useOptionalUser();

  if (user === undefined) return <div className="h-10 w-40" aria-hidden />;

  if (!user)
    return (
      <div className="flex items-center gap-3">
        <a href="/login" className="rounded-full px-4 py-2 text-sm text-zinc-300 transition hover:text-white">Log in</a>
        <a href="/signup" className="rounded-full bg-white px-5 py-2.5 text-sm font-semibold text-black transition hover:bg-orange-100">Sign up</a>
      </div>
    );

  return (
    <div className="flex items-center gap-3 text-sm">
      <a href={user.role === "admin" ? "/admin" : "/dashboard"} className="text-zinc-300 transition hover:text-white">{user.role === "admin" ? "Admin" : "Dashboard"}</a>
      <button onClick={logout} className="rounded-full border border-white/15 px-4 py-2 text-xs text-zinc-200 transition hover:border-orange-400">Log out</button>
      <span title={user.email} className="flex h-9 w-9 items-center justify-center rounded-full bg-orange-500 font-semibold text-black">
        {user.name.charAt(0).toUpperCase()}
      </span>
    </div>
  );
}
