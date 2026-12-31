import { JobDetailPage } from "@/src/features/jobs/job-detail-page";

export default async function JobDetailRoute({ params, searchParams }: {
  params: Promise<{ jobId: string }>;
  searchParams: Promise<{ runId?: string | string[] }>;
}) {
  const { jobId } = await params;
  const { runId } = await searchParams;
  return <JobDetailPage jobId={jobId} runId={typeof runId === "string" ? runId : runId ? "" : undefined} />;
}
