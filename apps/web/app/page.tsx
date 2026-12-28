"use client";

import { createApiClient, type components } from "@ai-career-agent/api-client";
import { useCallback, useEffect, useMemo, useState } from "react";

const SESSION_IDLE_MS = 30 * 60 * 1000;
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || "http://localhost:8000";

type CurrentUser = components["schemas"]["CurrentUserResponse"];
type ViewState =
  | { status: "loading" }
  | { status: "anonymous"; expired: boolean }
  | { status: "authenticated"; user: CurrentUser; csrfToken: string }
  | { status: "unavailable" };

export default function Home() {
  const [view, setView] = useState<ViewState>({ status: "loading" });
  const api = useMemo(() => createApiClient(API_BASE_URL), []);

  const refreshSession = useCallback(async (signal?: AbortSignal) => {
    try {
      const { data: user, response } = await api.GET("/api/v1/auth/me", {
        cache: "no-store",
        signal,
      });
      if (response.status === 401) {
        setView((current) => ({
          status: "anonymous",
          expired: current.status === "authenticated",
        }));
        return;
      }
      if (response.status !== 200 || !user) {
        setView({ status: "unavailable" });
        return;
      }

      const { data: csrf, response: csrfResponse } = await api.GET(
        "/api/v1/auth/csrf",
        { cache: "no-store", signal },
      );
      if (csrfResponse.status === 401) {
        setView({ status: "anonymous", expired: true });
        return;
      }
      if (csrfResponse.status !== 200 || !csrf) {
        setView({ status: "unavailable" });
        return;
      }
      setView({ status: "authenticated", user, csrfToken: csrf.token });
    } catch {
      setView({ status: "unavailable" });
    }
  }, [api]);

  useEffect(() => {
    const controller = new AbortController();
    void refreshSession(controller.signal);
    return () => controller.abort();
  }, [refreshSession]);

  useEffect(() => {
    if (view.status !== "authenticated") return;
    const timeout = window.setTimeout(
      () => setView({ status: "anonymous", expired: true }),
      SESSION_IDLE_MS,
    );
    const onFocus = () => void refreshSession();
    window.addEventListener("focus", onFocus);
    return () => {
      window.clearTimeout(timeout);
      window.removeEventListener("focus", onFocus);
    };
  }, [refreshSession, view]);

  function startAuthentication(mode: "login" | "register") {
    const base = API_BASE_URL.replace(/\/+$/, "");
    window.location.assign(
      `${base}/api/v1/auth/oidc/start?mode=${mode}&next=%2F`,
    );
  }

  async function logout(csrfToken: string) {
    try {
      const { response } = await api.POST("/api/v1/auth/logout", {
        headers: { "x-csrf-token": csrfToken },
      });
      if (response.status === 204 || response.status === 401) {
        setView({ status: "anonymous", expired: response.status === 401 });
      } else {
        setView({ status: "unavailable" });
      }
    } catch {
      setView({ status: "unavailable" });
    }
  }

  return (
    <main>
      <h1>AI Career Agent</h1>
      {view.status === "loading" && <p role="status">Checking your session…</p>}
      {view.status === "unavailable" && (
        <section>
          <p role="alert">Authentication is temporarily unavailable.</p>
          <button type="button" onClick={() => void refreshSession()}>
            Try again
          </button>
        </section>
      )}
      {view.status === "anonymous" && (
        <section>
          <p role="status">
            {view.expired ? "Your session has expired. " : ""}
            Sign in or create an account to continue.
          </p>
          <button type="button" onClick={() => startAuthentication("login")}>
            Sign in
          </button>
          <button type="button" onClick={() => startAuthentication("register")}>
            Create account
          </button>
        </section>
      )}
      {view.status === "authenticated" && (
        <section>
          <p>
            Signed in as <strong>{view.user.email}</strong>
          </p>
          {!view.user.email_verified && (
            <p role="status">Verify your email address to access the application.</p>
          )}
          <button type="button" onClick={() => void logout(view.csrfToken)}>
            Sign out
          </button>
        </section>
      )}
    </main>
  );
}
