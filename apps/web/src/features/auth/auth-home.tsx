"use client";

import Link from "next/link";
import { ArrowRight, BriefcaseBusiness, ChartNoAxesCombined, CircleUserRound, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { ErrorAlert } from "@/src/components/error-alert";
import { Badge } from "@/src/components/ui/badge";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import { API_BASE_URL } from "@/src/lib/api";
import { sessionError, unavailableMessage, useSession } from "./session";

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
      <header className="page-heading">
        <p className="eyebrow">Career preparation workspace</p>
        <h1>AI Career Agent</h1>
        <p>Organize your profile, explore permitted job listings, and review transparent match analysis.</p>
      </header>
      <ErrorAlert message={authError} />
      <ErrorAlert message={logoutError} />
      {logoutBusy && <p role="status">Signing out…</p>}
      {logoutError && session.status !== "authenticated" && (
        <div className="form-actions">
          <Button variant="outline" disabled={logoutBusy} onClick={() => void signOut()}>Retry sign out</Button>
          <Button variant="ghost" disabled={logoutBusy} onClick={() => {
            void refresh().then((user) => { if (user) setLogoutError(null); });
          }}>Check current session</Button>
        </div>
      )}
      {session.status === "loading" && (
        <Card className="max-w-2xl"><p role="status">Checking your session…</p></Card>
      )}
      {session.status === "authenticated" && revalidating && (
        <Card className="max-w-2xl"><p role="status">Checking your session…</p></Card>
      )}
      {session.status === "unavailable" && (
        <Card className="max-w-2xl">
          <p role="alert">{unavailableMessage(session.error)}</p>
          <Button variant="outline" onClick={() => void refresh()}>Try again</Button>
        </Card>
      )}
      {session.status === "anonymous" && !logoutError && !logoutBusy && (
        <Card className="max-w-2xl">
          <div className="flex items-start gap-3">
            <span className="brand-mark" aria-hidden="true"><ShieldCheck size={19} /></span>
            <div>
              <h2 className="m-0 text-lg font-semibold">Your workspace starts here</h2>
              <p className="mt-1 text-slate-600" role="status">Sign in or create an account to continue.</p>
            </div>
          </div>
          <div className="form-actions">
            <form action={start} method="get">
              <input type="hidden" name="mode" value="login" />
              <input type="hidden" name="next" value="/" />
              <Button type="submit">Sign in</Button>
            </form>
            <form action={start} method="get">
              <input type="hidden" name="mode" value="register" />
              <input type="hidden" name="next" value="/" />
              <Button type="submit" variant="outline">Create account</Button>
            </form>
          </div>
        </Card>
      )}
      {session.status === "authenticated" && (
        <section hidden={revalidating} aria-label="Account overview">
          <Card className="max-w-3xl">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="eyebrow">Account status</p>
                <h2 className="m-0 text-lg font-semibold">Signed in as <span className="break-all">{session.user.email}</span></h2>
              </div>
              <Badge variant={session.user.email_verified ? "default" : "secondary"}>
                {session.user.email_verified ? "Verified account" : "Email verification required"}
              </Badge>
            </div>
            {!session.user.email_verified && (
              <p className="mt-4 text-slate-600" role="status">Verify your email address to access the application.</p>
            )}
            <div className="form-actions">
              <Button variant="outline" disabled={logoutBusy} onClick={() => void signOut()}>
                {logoutBusy ? "Signing out…" : "Sign out"}
              </Button>
            </div>
          </Card>
          {session.user.email_verified && (
            <section className="page-section" aria-labelledby="quick-actions-title">
              <p className="eyebrow">Workspace</p>
              <h2 id="quick-actions-title" className="text-xl font-semibold">Choose where to continue</h2>
              <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <Card className="flex min-h-44 flex-col">
                  <CircleUserRound className="text-blue-700" size={22} aria-hidden="true" />
                  <h3 className="mt-3 text-base font-semibold">Your profile</h3>
                  <p className="mb-4 text-sm text-slate-600">Manage candidate-confirmed facts and evidence references.</p>
                  <Link className="mt-auto inline-flex items-center gap-2 font-semibold" href="/profile">
                    Manage profile <ArrowRight size={16} aria-hidden="true" />
                  </Link>
                </Card>
                <Card className="flex min-h-44 flex-col">
                  <BriefcaseBusiness className="text-blue-700" size={22} aria-hidden="true" />
                  <h3 className="mt-3 text-base font-semibold">Job catalog</h3>
                  <p className="mb-4 text-sm text-slate-600">Browse permitted listings and review source freshness.</p>
                  <Link className="mt-auto inline-flex items-center gap-2 font-semibold" href="/jobs">
                    Browse jobs <ArrowRight size={16} aria-hidden="true" />
                  </Link>
                </Card>
                <Card className="flex min-h-44 flex-col">
                  <ChartNoAxesCombined className="text-blue-700" size={22} aria-hidden="true" />
                  <h3 className="mt-3 text-base font-semibold">Match analysis</h3>
                  <p className="mb-4 text-sm text-slate-600">Compare structured profile facts with job requirements.</p>
                  <Link className="mt-auto inline-flex items-center gap-2 font-semibold" href="/matches">
                    Find matching jobs <ArrowRight size={16} aria-hidden="true" />
                  </Link>
                </Card>
              </div>
            </section>
          )}
        </section>
      )}
    </main>
  );
}
