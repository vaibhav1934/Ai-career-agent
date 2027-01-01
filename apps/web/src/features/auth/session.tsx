"use client";

import type { components } from "@ai-career-agent/api-client";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, ApiError, checkResponse, requestIdFrom, withReference } from "@/src/lib/api";
import { clearQueryClient, getQueryClient } from "@/src/lib/query-client";

type User = components["schemas"]["CurrentUserResponse"];
type Session = { status: "loading" } | { status: "anonymous" } |
  { status: "authenticated"; user: User } | { status: "unavailable"; error?: ApiError };

export const unavailableMessage = (error?: ApiError) =>
  withReference("Authentication is temporarily unavailable.", error);
type SessionContextValue = {
  session: Session;
  revalidating: boolean;
  refresh: (reveal?: boolean) => Promise<User | null>;
  expire: () => void;
  logout: () => Promise<void>;
  isCurrentVerifiedUser: (userId: string) => boolean;
  getSessionRevision: () => number;
};

function sessionIdentity(session: Session): string {
  return session.status === "authenticated"
    ? `${session.user.email_verified ? "verified" : "unverified"}:${session.user.id}`
    : session.status;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session>({ status: "loading" });
  const [revalidating, setRevalidating] = useState(false);
  const generation = useRef(0);
  const active = useRef<AbortController | null>(null);
  const pendingLogoutToken = useRef<string | null>(null);
  const cacheIdentity = useRef("loading");
  const sessionRevision = useRef(0);
  const authenticated = useRef(false);
  const revalidatingNow = useRef(false);

  const isCurrentVerifiedUser = useCallback((userId: string) =>
    !revalidatingNow.current && cacheIdentity.current === `verified:${userId}`, []);
  const getSessionRevision = useCallback(() => sessionRevision.current, []);

  const updateSession = useCallback((next: Session) => {
    const identity = sessionIdentity(next);
    if (identity !== cacheIdentity.current) {
      sessionRevision.current += 1;
      clearQueryClient(getQueryClient());
      cacheIdentity.current = identity;
    }
    authenticated.current = next.status === "authenticated";
    setSession(next);
  }, []);

  const expire = useCallback(() => {
    generation.current += 1;
    active.current?.abort();
    active.current = null;
    revalidatingNow.current = false;
    setRevalidating(false);
    updateSession({ status: "anonymous" });
  }, [updateSession]);

  const refresh = useCallback(async (reveal = true): Promise<User | null> => {
    const sequence = ++generation.current;
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    if (reveal) {
      revalidatingNow.current = true;
      setRevalidating(true);
    }
    try {
      const result = await api.GET("/api/v1/auth/me", {
        cache: "no-store",
        signal: controller.signal,
      });
      if (sequence !== generation.current) return null;
      if (result.response.status === 401) {
        updateSession({ status: "anonymous" });
        return null;
      }
      if (!result.response.ok || !result.data) {
        if (reveal || authenticated.current) {
          const error = new ApiError(result.response.status, "other", requestIdFrom(result.response));
          updateSession({ status: "unavailable", error });
        }
        return null;
      }
      const next: Session = { status: "authenticated", user: result.data };
      if (reveal) updateSession(next);
      else if (authenticated.current && sessionIdentity(next) !== cacheIdentity.current) {
        updateSession({ status: "unavailable" });
        return null;
      }
      return result.data;
    } catch {
      if ((reveal || authenticated.current) && sequence === generation.current && !controller.signal.aborted) {
        updateSession({ status: "unavailable" });
      }
      return null;
    } finally {
      if (sequence === generation.current) {
        active.current = null;
        if (revalidatingNow.current) {
          revalidatingNow.current = false;
          setRevalidating(false);
        }
      }
    }
  }, [updateSession]);

  useEffect(() => {
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) void refresh();
    });
    return () => {
      cancelled = true;
      generation.current += 1;
      active.current?.abort();
    };
  }, [refresh]);

  useEffect(() => {
    if (session.status !== "authenticated") return;
    const timeout = window.setTimeout(expire, 30 * 60 * 1000);
    return () => window.clearTimeout(timeout);
  }, [expire, session]);

  useEffect(() => {
    const onFocus = () => {
      if (authenticated.current) void refresh();
    };
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [refresh]);

  const logout = useCallback(async () => {
    const token = session.status === "authenticated" ? session.user.csrf_token : pendingLogoutToken.current;
    if (!token) throw new Error("No session is available to sign out.");
    pendingLogoutToken.current = token;
    expire();
    const result = await api.POST("/api/v1/auth/logout", {
      headers: { "x-csrf-token": token },
    });
    if (result.response.status !== 401) checkResponse(result);
    pendingLogoutToken.current = null;
  }, [expire, session]);

  return (
    <SessionContext.Provider value={{ session, revalidating, refresh, expire, logout, isCurrentVerifiedUser, getSessionRevision }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) throw new Error("SessionProvider is required");
  return context;
}

export async function sessionError(
  error: unknown,
  session: Pick<SessionContextValue, "expire" | "refresh">,
): Promise<string> {
  if (error instanceof ApiError && error.status === 401) {
    session.expire();
    return error.message;
  }
  if (error instanceof ApiError && error.status === 403) {
    const user = await session.refresh();
    if (user && !user.email_verified) {
      return withReference("Verify your email address to access the application.", error);
    }
    if (error.denial === "invalid-request") {
      return withReference("The security token or request origin was rejected. Check your session and retry.", error);
    }
    return withReference("This action is not permitted by the current policy. Check your session and retry.", error);
  }
  return error instanceof ApiError
    ? withReference(error.message, error)
    : "The service is temporarily unavailable. Please try again.";
}
