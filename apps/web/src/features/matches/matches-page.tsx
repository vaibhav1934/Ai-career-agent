"use client";

import Link from "next/link";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Alert } from "@/src/components/ui/alert";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import { Input } from "@/src/components/ui/input";
import { Skeleton } from "@/src/components/ui/skeleton";
import { useSession } from "@/src/features/auth/session";
import { JobsAccess, useJobsAccess } from "@/src/features/jobs/jobs-access";
import { isAuthError } from "@/src/features/jobs/queries";
import { ApiError, appendReference, withReference } from "@/src/lib/api";
import { MatchView } from "./match-view";
import { MatchRateError, SessionNotReady, useCreateMatch, useExpired, useMatchPages, uuid, type MatchCreated } from "./queries";

function MatchResults({ run }: { run: MatchCreated }) {
  const { ready, enabled, canRequest, allowRetry, onAuthError } = useJobsAccess();
  const expired = useExpired(run.expires_at);
  const query = useMatchPages(run.run_id, !expired);
  const paging = useRef(false);
  useEffect(() => { if (ready) onAuthError(query.error); }, [ready, onAuthError, query.error]);

  if (!ready) return <p role="status">Checking your session…</p>;
  if (expired) return <Alert>Match analysis is unavailable or expired.</Alert>;
  const unavailable = query.error instanceof ApiError && query.error.status === 404;
  const authError = isAuthError(query.error);
  const retry = () => { if (canRequest()) { allowRetry(); void query.refetch(); } };
  return (
    <section>
      <div className="mb-4">
        <h2 className="text-xl font-semibold">Ranked matches</h2>
        <p className="text-sm text-slate-600">
          Rubric: {run.rubric_version}; created: <time dateTime={run.created_at}>{run.created_at}</time>;
          {" "}expires: <time dateTime={run.expires_at}>{run.expires_at}</time>; snapshot count: {run.count}
        </p>
      </div>
      {(query.isPending || (query.isRefetching && !query.isFetchingNextPage)) && (
        <div className="space-y-3">
          <p role="status">Loading matches…</p>
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      )}
      {query.isError && (!query.data || unavailable || authError || !query.isFetchNextPageError) && (
        <Alert>{withReference(unavailable ? "Match analysis is unavailable or expired." : "Matches could not be loaded.", query.error)}{" "}
          <Button onClick={retry}>Retry loading matches</Button>
        </Alert>
      )}
      {query.data && !unavailable && !authError && !query.isRefetching && (!query.isError || query.isFetchNextPageError) && (
        <>
          {query.data.pages.every((page) => page.items.length === 0) && (
            <p className="empty-state">No matching jobs are available in this snapshot. Try another permitted status or source.</p>
          )}
          {query.data.pages.flatMap((page) => page.items).map((item) => <MatchView key={item.job_id} item={item} runId={run.run_id} />)}
          {query.isFetchNextPageError && <Alert>{withReference("Could not load more matches.", query.error)}</Alert>}
          {query.hasNextPage && (
            <Button disabled={!enabled || query.isFetchingNextPage} onClick={() => {
              if (!enabled || !canRequest() || paging.current) return;
              paging.current = true;
              void query.fetchNextPage({ cancelRefetch: false }).finally(() => { paging.current = false; });
            }}>{query.isFetchingNextPage ? "Loading more…" : query.isFetchNextPageError ? "Retry loading more" : "Load more"}</Button>
          )}
        </>
      )}
    </section>
  );
}

function MatchLauncher() {
  const { session, getSessionRevision } = useSession();
  const { userId, ready, enabled, canRequest, onAuthError, allowRetry } = useJobsAccess();
  const queryClient = useQueryClient();
  const mutation = useCreateMatch();
  const [status, setStatus] = useState<"active" | "stale">("active");
  const [source, setSource] = useState("");
  const [sourceError, setSourceError] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [run, setRun] = useState<MatchCreated | null>(() =>
    queryClient.getQueryData<MatchCreated>(["matches", "run", userId]) ?? null);
  const busy = useRef(false);
  const mounted = useRef(false);
  const revision = useRef(getSessionRevision());
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy.current || !enabled || !canRequest() || session.status !== "authenticated") return;
    const sourceId = source.trim();
    if (sourceId && !uuid.test(sourceId)) { setSourceError(true); return; }
    setSourceError(false);
    setMessage(null);
    busy.current = true;
    const checkingSession = "The request may have completed while your session was being checked. Check before trying again.";
    try {
      const { run: created, requestId } = await mutation.mutateAsync({
        body: { status, ...(sourceId ? { source_id: sourceId.toLowerCase() } : {}) },
        csrf: session.user.csrf_token,
      });
      if (mounted.current && canRequest()) {
        queryClient.setQueryData(["matches", "run", userId], created);
        setRun(created);
      } else if (mounted.current && revision.current === getSessionRevision()) {
        setMessage(appendReference(checkingSession, requestId));
      }
    } catch (error) {
      if (!mounted.current || revision.current !== getSessionRevision()) return;
      if (!canRequest() || error instanceof SessionNotReady) {
        setMessage(withReference(checkingSession, error));
        return;
      }
      const describe = (message: string) => setMessage(withReference(message, error));
      if (isAuthError(error)) { onAuthError(error); describe(error.message); }
      else if (error instanceof MatchRateError) describe(error.retryAfter
        ? `Too many requests. Wait ${error.retryAfter} seconds before trying again.`
        : "Too many requests. Please wait before trying again.");
      else if (error instanceof ApiError && error.status === 404) describe("No profile was found. Check or create your profile first.");
      else if (error instanceof ApiError && error.status === 409) describe("The matching scope is too large. Narrow your filters and try again.");
      else if (error instanceof ApiError && error.status < 500) describe(error.message);
      else describe("The request may have completed. Check before trying again.");
    } finally {
      busy.current = false;
    }
  };
  if (!ready) return <p role="status">Checking your session…</p>;
  return (
    <>
      <Card className="mb-6 max-w-4xl">
        <form onSubmit={(event) => void create(event)} noValidate>
          <h2 className="m-0 text-base font-semibold">Configure analysis</h2>
          <p className="text-sm text-slate-600">Compare structured profile facts with the selected permitted job scope.</p>
          <div className="grid gap-x-5 sm:grid-cols-2">
            <label htmlFor="match-status">Status
              <select id="match-status" value={status} disabled={!enabled || mutation.isPending} onChange={(event) => {
                if (event.target.value === "active" || event.target.value === "stale") setStatus(event.target.value);
              }}><option value="active">Active</option><option value="stale">Stale</option></select>
            </label>
            <label htmlFor="match-source">Source ID (optional UUID)
              <Input id="match-source" value={source} disabled={!enabled || mutation.isPending} onChange={(event) => setSource(event.target.value)}
                aria-invalid={sourceError} aria-describedby={sourceError ? "match-source-error" : undefined} />
            </label>
          </div>
          {sourceError && <p id="match-source-error" role="alert">Enter a UUID in 8-4-4-4-12 format, or leave this blank.</p>}
          <div className="form-actions">
            <Button type="submit" disabled={!enabled || mutation.isPending}>
              {mutation.isPending ? "Creating matches…" : "Find matching jobs"}
            </Button>
          </div>
        </form>
      </Card>
      {message && <Alert>{message}{message.startsWith("No profile") && <> <Link href="/profile">Manage your profile</Link></>}</Alert>}
      {!enabled && <Button onClick={() => { if (canRequest()) { allowRetry(); setMessage(null); } }}>Retry matching</Button>}
      {run && <MatchResults key={run.run_id} run={run} />}
    </>
  );
}

export function MatchesPage() {
  return (
    <main>
      <header className="page-heading">
        <p className="eyebrow">Transparent comparison</p>
        <h1>Matching jobs</h1>
        <p>Review explainable requirement coverage. Candidate-confirmed facts are assertions, and evidence references are not independently validated.</p>
      </header>
      <JobsAccess><MatchLauncher /></JobsAccess>
    </main>
  );
}
