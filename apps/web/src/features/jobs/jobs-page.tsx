"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/src/components/ui/alert";
import { Button } from "@/src/components/ui/button";
import { Input } from "@/src/components/ui/input";
import { ApiError } from "@/src/lib/api";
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
  const message = query.error instanceof ApiError ? query.error.message : "The service is temporarily unavailable. Please try again.";
  const retry = () => {
    if (!canRequest()) return;
    allowRetry();
    void query.refetch();
  };
  if (!ready) return <p role="status">Checking your session…</p>;
  return (
    <>
      <p><Link href="/matches">Find matching jobs</Link></p>
      <form onSubmit={applySource} noValidate>
        <label htmlFor="job-status">Status</label>
        <select id="job-status" value={status} disabled={!enabled} onChange={(event) => {
          const value = event.target.value;
          if (value === "active" || value === "stale" || value === "removed") setStatus(value);
        }}>
          <option value="active">Active</option><option value="stale">Stale</option><option value="removed">Removed</option>
        </select>
        <label htmlFor="job-source">Source ID (optional UUID)</label>
        <Input id="job-source" value={sourceInput} disabled={!enabled} onChange={(event) => setSourceInput(event.target.value)}
          aria-invalid={sourceError} aria-describedby={sourceError ? "job-source-error" : undefined} />
        {sourceError && <p id="job-source-error" role="alert">Enter a UUID in 8-4-4-4-12 format, or leave this blank.</p>}
        <Button type="submit" disabled={!enabled}>Apply source filter</Button>
      </form>
      {query.isPending && <p role="status">Loading jobs…</p>}
      {query.isError && (!query.data || authError) && (
        <Alert>{message} <Button onClick={retry}>Retry loading jobs</Button></Alert>
      )}
      {!authError && query.data && (
        <>
          {query.data.pages.every((page) => page.items.length === 0) && <p>No jobs found.</p>}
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
      <p><Link href="/">Home</Link></p>
      <h1>Browse jobs</h1>
      <JobsAccess><JobResults /></JobsAccess>
    </main>
  );
}
