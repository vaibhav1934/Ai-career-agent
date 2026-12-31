import Link from "next/link";
import { Badge } from "@/src/components/ui/badge";
import { Card } from "@/src/components/ui/card";
import { safeReferenceUrl } from "@/src/lib/safe-url";
import type { Job } from "./queries";

export function JobView({ job, detail = false }: { job: Job; detail?: boolean }) {
  const safeUrl = job.source_url ? safeReferenceUrl(job.source_url) : null;
  const statusVariant = job.status === "active" ? "default" : job.status === "stale" ? "secondary" : "outline";
  return (
    <Card className="my-4 p-5 sm:p-6">
      <div className="job-card-heading">
        <div className="min-w-0">
          {detail ? <h2 className="whitespace-pre-wrap">{job.title}</h2> :
            <h2 className="whitespace-pre-wrap"><Link href={`/jobs/${encodeURIComponent(job.id)}`}>{job.title}</Link></h2>}
          <p className="job-summary whitespace-pre-wrap">{job.organization}{job.location ? ` · ${job.location}` : ""}</p>
        </div>
        <Badge variant={statusVariant}>{job.status}</Badge>
      </div>
      {job.status === "removed" && <p>Removed means locally observed missing, not that the position was filled.</p>}
      {detail && job.description && (
        <section className="page-section">
          <h3 className="text-base font-semibold">Description</h3>
          <p className="whitespace-pre-wrap text-slate-700">{job.description}</p>
        </section>
      )}
      <details className="metadata-footer">
        <summary className="cursor-pointer font-semibold">Source and freshness details</summary>
        <dl className="mt-3 grid gap-x-3 gap-y-1 whitespace-pre-wrap sm:grid-cols-[8rem_1fr]">
          <dt className="font-semibold">Provider</dt><dd className="m-0">{job.provider}</dd>
          <dt className="font-semibold">Source ID</dt><dd className="m-0">{job.source_id}</dd>
          <dt className="font-semibold">External ID</dt><dd className="m-0">{job.external_id}</dd>
          <dt className="font-semibold">First seen</dt><dd className="m-0"><time dateTime={job.first_seen_at}>{job.first_seen_at}</time></dd>
          <dt className="font-semibold">Last seen</dt><dd className="m-0"><time dateTime={job.last_seen_at}>{job.last_seen_at}</time></dd>
          <dt className="font-semibold">Source updated</dt><dd className="m-0">{job.source_updated_at
            ? <time dateTime={job.source_updated_at}>{job.source_updated_at}</time> : "Unknown"}</dd>
        </dl>
      </details>
      <p className="metadata-footer mt-0">{safeUrl
        ? <a href={safeUrl} target="_blank" rel="noopener noreferrer">Open source page</a>
        : <span>Source link unavailable</span>}</p>
    </Card>
  );
}
