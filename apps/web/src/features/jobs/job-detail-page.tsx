"use client";

import { useEffect } from "react";
import { Alert } from "@/src/components/ui/alert";
import { Button } from "@/src/components/ui/button";
import { Skeleton } from "@/src/components/ui/skeleton";
import { ApiError, withReference } from "@/src/lib/api";
import { MatchDetailPanel } from "@/src/features/matches/match-detail-panel";
import { JobsAccess, useJobsAccess } from "./jobs-access";
import { JobView } from "./job-view";
import { isAuthError, useJob } from "./queries";

function JobDetail({ jobId, runId }: { jobId: string; runId?: string }) {
  const { userId, onAuthError, ready, enabled, allowRetry, canRequest } = useJobsAccess();
  const query = useJob(userId, jobId, enabled);
  useEffect(() => { if (ready) onAuthError(query.error); }, [ready, onAuthError, query.error]);

  if (!ready) return <p role="status">Checking your session…</p>;
  if (query.isPending) return (
    <div className="space-y-3" aria-label="Loading job">
      <p role="status">Loading job…</p>
      <Skeleton className="h-52 w-full" />
    </div>
  );
  if (query.isError) return (
    <Alert>
      {withReference(
        query.error instanceof ApiError ? query.error.message : "The service is temporarily unavailable. Please try again.",
        query.error,
      )}
      {" "}<Button onClick={() => {
        if (canRequest()) { allowRetry(); void query.refetch(); }
      }}>Retry loading job</Button>
    </Alert>
  );
  return !isAuthError(query.error) && query.data ? (
    <><JobView job={query.data} detail />{runId !== undefined && <MatchDetailPanel jobId={jobId} runId={runId} />}</>
  ) : null;
}

export function JobDetailPage({ jobId, runId }: { jobId: string; runId?: string }) {
  return (
    <main>
      <header className="page-heading">
        <p className="eyebrow">Catalog listing</p>
        <h1>Job details</h1>
        <p>Review the current listing and its source context.</p>
      </header>
      <JobsAccess><JobDetail jobId={jobId} runId={runId} /></JobsAccess>
    </main>
  );
}
