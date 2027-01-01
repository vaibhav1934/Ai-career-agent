"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { Alert } from "@/src/components/ui/alert";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import { Input } from "@/src/components/ui/input";
import { Skeleton } from "@/src/components/ui/skeleton";
import { ApiError, withReference } from "@/src/lib/api";
import { JobsAccess, useJobsAccess } from "./jobs-access";
import { JobView } from "./job-view";
import { isAuthError, useJobs, type JobStatus } from "./queries";

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function JobResults() {
  const { userId, onAuthError, ready, enabled, allowRetry, canRequest } = useJobsAccess();
  const [status, setStatus] = useState<JobStatus>("active");
  const [sourceInput, setSourceInput] = useState("");
  const [sourceId, setSourceId] = useState<string | null>(null);
  const [sourceError, setSourceError] = useState(false);
  const query = useJobs(userId, status, sourceId, enabled);

  useEffect(() => { if (ready) onAuthError(query.error); }, [ready, onAuthError, query.error]);

  const applySource = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const value = sourceInput.trim();
    if (value && !uuid.test(value)) {
      setSourceError(true);
      return;
    }
    setSourceError(false);
    setSourceId(value ? value.toLowerCase() : null);
  };
  const authError = isAuthError(query.error);
  const message = withReference(
    query.error instanceof ApiError ? query.error.message : "The service is temporarily unavailable. Please try again.",
    query.error,
  );
  const retry = () => {
    if (!canRequest()) return;
    allowRetry();
    void query.refetch();
  };
  if (!ready) return <p role="status">Checking your session…</p>;
  return (
    <>
      <Card className="mb-6 max-w-4xl">
        <form onSubmit={applySource} noValidate>
          <div className="mb-3">
            <h2 className="m-0 text-base font-semibold">Filter the catalog</h2>
            <p className="mb-0 mt-1 text-sm text-slate-600">Choose a status and optionally narrow results to one source.</p>
          </div>
          <div className="grid gap-x-5 sm:grid-cols-2">
            <label htmlFor="job-status">Status
              <select id="job-status" value={status} disabled={!enabled} onChange={(event) => {
                const value = event.target.value;
                if (value === "active" || value === "stale" || value === "removed") setStatus(value);
              }}>
                <option value="active">Active</option><option value="stale">Stale</option><option value="removed">Removed</option>
              </select>
            </label>
            <label htmlFor="job-source">Source ID (optional UUID)
              <Input id="job-source" value={sourceInput} disabled={!enabled} onChange={(event) => setSourceInput(event.target.value)}
                aria-invalid={sourceError} aria-describedby={sourceError ? "job-source-error" : undefined} />
            </label>
          </div>
          {sourceError && <p id="job-source-error" role="alert">Enter a UUID in 8-4-4-4-12 format, or leave this blank.</p>}
          <div className="form-actions">
            <Button type="submit" variant="outline" disabled={!enabled}>Apply source filter</Button>
            <Button asChild variant="secondary"><Link href="/matches">Find matching jobs</Link></Button>
          </div>
        </form>
      </Card>
      {query.isPending && (
        <div className="space-y-3" aria-label="Loading jobs">
          <p role="status">Loading jobs…</p>
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      )}
      {query.isError && (!query.data || authError) && (
        <Alert>{message} <Button onClick={retry}>Retry loading jobs</Button></Alert>
      )}
      {!authError && query.data && (
        <>
          {query.data.pages.every((page) => page.items.length === 0) && (
            <div className="empty-state">
              <p className="m-0">No jobs found.</p>
              <p className="mb-0 mt-1">Try another status or source.</p>
            </div>
          )}
          {query.data.pages.flatMap((page) => page.items).map((job) => <JobView key={job.id} job={job} />)}
          {query.isFetchNextPageError && <Alert>{message}</Alert>}
          {query.isRefetchError && !query.isFetchNextPageError && (
            <Alert>{message} <Button onClick={retry}>Retry loading jobs</Button></Alert>
          )}
          {query.hasNextPage && (
            <Button disabled={query.isFetchingNextPage} onClick={() => {
              if (enabled && canRequest()) void query.fetchNextPage({ cancelRefetch: false });
            }}>
              {query.isFetchingNextPage ? "Loading more…" : query.isFetchNextPageError ? "Retry loading more" : "Load more"}
            </Button>
          )}
        </>
      )}
    </>
  );
}

export function JobsPage() {
  return (
    <main>
      <header className="page-heading">
        <p className="eyebrow">Permitted catalog</p>
        <h1>Browse jobs</h1>
        <p>Explore locally available job listings and their source freshness. Listings are not endorsements or guarantees.</p>
      </header>
      <JobsAccess><JobResults /></JobsAccess>
    </main>
  );
}
