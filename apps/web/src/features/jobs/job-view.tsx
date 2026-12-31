import Link from "next/link";
import { Badge } from "@/src/components/ui/badge";
import { Card } from "@/src/components/ui/card";
import { safeReferenceUrl } from "@/src/lib/safe-url";
import type { Job } from "./queries";

export function JobView({ job, detail = false }: { job: Job; detail?: boolean }) {
  const safeUrl = job.source_url ? safeReferenceUrl(job.source_url) : null;
  return (
    <Card>
      {detail ? <h2 className="whitespace-pre-wrap">{job.title}</h2> :
        <h2 className="whitespace-pre-wrap"><Link href={`/jobs/${encodeURIComponent(job.id)}`}>{job.title}</Link></h2>}
      <p className="whitespace-pre-wrap">{job.organization}</p>
      {job.location && <p className="whitespace-pre-wrap">{job.location}</p>}
      <p>Status: <Badge>{job.status}</Badge></p>
      {job.status === "removed" && <p>Removed means locally observed missing, not that the position was filled.</p>}
      <dl className="whitespace-pre-wrap">
        <dt>Provider</dt><dd>{job.provider}</dd>
        <dt>Source ID</dt><dd>{job.source_id}</dd>
        <dt>External ID</dt><dd>{job.external_id}</dd>
        <dt>First seen</dt><dd><time dateTime={job.first_seen_at}>{job.first_seen_at}</time></dd>
        <dt>Last seen</dt><dd><time dateTime={job.last_seen_at}>{job.last_seen_at}</time></dd>
        <dt>Source updated</dt><dd>{job.source_updated_at
          ? <time dateTime={job.source_updated_at}>{job.source_updated_at}</time> : "Unknown"}</dd>
      </dl>
      <p>{safeUrl
        ? <a href={safeUrl} target="_blank" rel="noopener noreferrer">Open source page</a>
        : "Source link unavailable"}</p>
      {detail && job.description && <section><h3>Description</h3><p className="whitespace-pre-wrap">{job.description}</p></section>}
    </Card>
  );
}
