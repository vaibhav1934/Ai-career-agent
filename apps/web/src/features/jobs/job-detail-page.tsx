"use client";

import Link from "next/link";
import { useEffect } from "react";
import { Alert } from "@/src/components/ui/alert";
import { Button } from "@/src/components/ui/button";
import { ApiError } from "@/src/lib/api";
import { MatchDetailPanel } from "@/src/features/matches/match-detail-panel";
import { JobsAccess, useJobsAccess } from "./jobs-access";
import { JobView } from "./job-view";
import { isAuthError, useJob } from "./queries";

function JobDetail({ jobId, runId }: { jobId: string; runId?: string }) {
  const { userId, onAuthError, ready, enabled, allowRetry, canRequest } = useJobsAccess();
  const query = useJob(userId, jobId, enabled);
  useEffect(() => { if (ready) onAuthError(query.error); }, [ready, onAuthError, query.error]);

  if (!ready) return <p role="status">Checking your session…</p>;
  if (query.isPending) return <p role="status">Loading job…</p>;
  if (query.isError) return (
    <Alert>
      {query.error instanceof ApiError ? query.error.message : "The service is temporarily unavailable. Please try again."}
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
      <p><Link href="/jobs">Back to jobs</Link></p>
      <h1>Job details</h1>
      <JobsAccess><JobDetail jobId={jobId} runId={runId} /></JobsAccess>
    </main>
  );
}
