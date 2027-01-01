"use client";

import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { sessionError, unavailableMessage, useSession } from "@/src/features/auth/session";
import { isAuthError } from "./queries";

type JobsAccessValue = {
  userId: string; onAuthError: (error: unknown) => void; ready: boolean; enabled: boolean;
  allowRetry: () => void; canRequest: () => boolean;
};
const JobsContext = createContext<JobsAccessValue | null>(null);

export function useJobsAccess() {
  const context = useContext(JobsContext);
  if (!context) throw new Error("JobsAccess is required");
  return context;
}

function VerifiedJobs({ userId, children }: { userId: string; children: ReactNode }) {
  const { revalidating, refresh, expire, isCurrentVerifiedUser, getSessionRevision } = useSession();
  const revision = useRef(getSessionRevision());
  const canRequest = useCallback(() =>
    revision.current === getSessionRevision() && isCurrentVerifiedUser(userId),
  [getSessionRevision, isCurrentVerifiedUser, userId]);
  const handled = useRef<unknown>(null);
  // A persistent denial must not refetch automatically after revalidation.
  const [blocked, setBlocked] = useState(false);
  const onAuthError = useCallback((error: unknown) => {
    if (!isAuthError(error) || handled.current === error || !canRequest()) return;
    handled.current = error;
    setBlocked(true);
    void sessionError(error, { refresh, expire });
  }, [canRequest, expire, refresh]);

  return (
    <JobsContext.Provider value={{
      userId, onAuthError, ready: !revalidating, enabled: !revalidating && !blocked,
      allowRetry: () => setBlocked(false), canRequest,
    }}>{children}</JobsContext.Provider>
  );
}

export function JobsAccess({ children }: { children: ReactNode }) {
  const { session, refresh, getSessionRevision } = useSession();
  if (session.status === "loading") return <p role="status">Checking your session…</p>;
  if (session.status === "anonymous") return <p role="status">Please sign in to browse jobs.</p>;
  if (session.status === "unavailable") return (
    <section>
      <p role="alert">{unavailableMessage(session.error)}</p>
      <button type="button" onClick={() => void refresh()}>Try again</button>
    </section>
  );
  if (!session.user.email_verified) return <p role="status">Verify your email address to access the application.</p>;
  return <VerifiedJobs key={`${session.user.id}:${getSessionRevision()}`} userId={session.user.id}>{children}</VerifiedJobs>;
}
