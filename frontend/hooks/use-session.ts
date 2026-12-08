"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError, tokenStore, type User } from "@/lib/api";

export function useSession() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [onboardingCompleted, setOnboardingCompleted] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!tokenStore.get()) {
      router.replace("/login");
      return;
    }
    api
      .me()
      .then((session) => {
        setUser(session.user);
        setOnboardingCompleted(session.onboarding_completed);
        setLoading(false);
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) tokenStore.clear();
        router.replace("/login");
      });
  }, [router]);

  const logout = () => {
    tokenStore.clear();
    router.replace("/login");
  };

  return { user, onboardingCompleted, loading, logout };
}
