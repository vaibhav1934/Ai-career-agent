"use client";

import Link from "next/link";
import { useState } from "react";
import { ErrorAlert } from "@/src/components/error-alert";
import { API_BASE_URL } from "@/src/lib/api";
import { sessionError, useSession } from "./session";

export function AuthHome({ authError }: { authError: string | null }) {
  const { session, revalidating, refresh, expire, logout } = useSession();
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [logoutBusy, setLogoutBusy] = useState(false);
  const start = `${API_BASE_URL.replace(/\/+$/, "")}/api/v1/auth/oidc/start`;
  const signOut = async () => {
    setLogoutBusy(true);
    setLogoutError(null);
    try {
      await logout();
    } catch (error) {
      const detail = await sessionError(error, { refresh: () => refresh(false), expire });
      setLogoutError(`Sign-out failed. Your session may still be active. ${detail}`);
    } finally {
      setLogoutBusy(false);
    }
  };
  return (
    <main>
      <h1>AI Career Agent</h1>
      <ErrorAlert message={authError} />
      <ErrorAlert message={logoutError} />
      {logoutBusy && <p role="status">Signing out…</p>}
      {logoutError && session.status !== "authenticated" && (
        <section>
          <button type="button" disabled={logoutBusy} onClick={() => void signOut()}>Retry sign out</button>
          <button type="button" disabled={logoutBusy} onClick={() => {
            void refresh().then((user) => { if (user) setLogoutError(null); });
          }}>Check current session</button>
        </section>
      )}
      {session.status === "loading" && <p role="status">Checking your session…</p>}
      {session.status === "authenticated" && revalidating && <p role="status">Checking your session…</p>}
      {session.status === "unavailable" && (
        <section>
          <p role="alert">Authentication is temporarily unavailable.</p>
          <button type="button" onClick={() => void refresh()}>Try again</button>
        </section>
      )}
      {session.status === "anonymous" && !logoutError && !logoutBusy && (
        <section>
          <p role="status">Sign in or create an account to continue.</p>
          <form action={start} method="get">
            <input type="hidden" name="mode" value="login" />
            <input type="hidden" name="next" value="/" />
            <button type="submit">Sign in</button>
          </form>
          <form action={start} method="get">
            <input type="hidden" name="mode" value="register" />
            <input type="hidden" name="next" value="/" />
            <button type="submit">Create account</button>
          </form>
        </section>
      )}
      {session.status === "authenticated" && (
        <section hidden={revalidating}>
          <p>Signed in as <strong>{session.user.email}</strong></p>
          {!session.user.email_verified && <p role="status">Verify your email address to access the application.</p>}
          {session.user.email_verified && <p><Link href="/profile">Manage your profile</Link></p>}
          {session.user.email_verified && <p><Link href="/jobs">Browse jobs</Link></p>}
          {session.user.email_verified && <p><Link href="/matches">Find matching jobs</Link></p>}
          <button type="button" disabled={logoutBusy} onClick={() => void signOut()}>Sign out</button>
        </section>
      )}
    </main>
  );
}
