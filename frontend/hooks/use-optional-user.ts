"use client";

import { useEffect, useState } from "react";
import { api, ApiError, tokenStore, type User } from "@/lib/api";

// For public pages: resolves the signed-in user (verified with the API), or null when nobody is logged in.
// `undefined` means it is still checking.
export function useOptionalUser() {
  const [user, setUser] = useState<User | null | undefined>(undefined);

  useEffect(() => {
    if (!tokenStore.get()) {
      setUser(null);
      return;
    }
    api
      .me()
      .then((session) => setUser(session.user))
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) tokenStore.clear();
        setUser(null);
      });
  }, []);

  const logout = () => {
    tokenStore.clear();
    window.location.reload();
  };

  return { user, logout };
}
