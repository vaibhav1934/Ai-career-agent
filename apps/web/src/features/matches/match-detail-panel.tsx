"use client";

import Link from "next/link";
import { useEffect } from "react";
import { Alert } from "@/src/components/ui/alert";
import { Button } from "@/src/components/ui/button";
import { Skeleton } from "@/src/components/ui/skeleton";
import { useJobsAccess } from "@/src/features/jobs/jobs-access";
import { ApiError, withReference } from "@/src/lib/api";
import { MatchView } from "./match-view";
import { useExpired, useMatchDetail, uuid } from "./queries";

function MatchDetailContent({ data }: { data: NonNullable<ReturnType<typeof useMatchDetail>["data"]> }) {
  const expired = useExpired(data.expires_at);
  if (expired) return <Alert>Match analysis is unavailable or expired.</Alert>;
  return (
    <section className="page-section">
      <Button asChild variant="outline" size="sm"><Link href="/matches">Back to matches</Link></Button>
      <h2 className="text-xl font-semibold">Match explanation</h2>
      <p className="text-sm text-slate-600">Rubric: {data.rubric_version}; expires: <time dateTime={data.expires_at}>{data.expires_at}</time></p>
      <MatchView item={data.item} runId={data.run_id} detail />
    </section>
  );
}

export function MatchDetailPanel({ runId, jobId }: { runId: string; jobId: string }) {
  const { ready, onAuthError, canRequest, allowRetry } = useJobsAccess();
  const valid = uuid.test(runId) && uuid.test(jobId);
  const query = useMatchDetail(runId, jobId, valid);
  useEffect(() => { if (ready) onAuthError(query.error); }, [ready, onAuthError, query.error]);

  if (!ready) return <p role="status">Checking your session…</p>;
  if (!valid) return <Alert>Match analysis is unavailable.</Alert>;
  if (query.isPending || query.isFetching) return (
    <div className="space-y-3">
      <p role="status">Loading match analysis…</p>
      <Skeleton className="h-56 w-full" />
    </div>
  );
  if (query.isError || !query.data) return (
    <Alert>
      {withReference(query.error instanceof ApiError && query.error.status === 404
        ? "Match analysis is unavailable or expired." : "Match analysis could not be loaded.", query.error)}
      {" "}<Button onClick={() => { if (canRequest()) { allowRetry(); void query.refetch(); } }}>Retry match analysis</Button>
    </Alert>
  );
  return <MatchDetailContent key={query.data.expires_at} data={query.data} />;
}
