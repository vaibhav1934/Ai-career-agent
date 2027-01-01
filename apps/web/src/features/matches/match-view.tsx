import Link from "next/link";
import { Badge } from "@/src/components/ui/badge";
import { Card } from "@/src/components/ui/card";
import { safeReferenceUrl } from "@/src/lib/safe-url";
import type { MatchItem } from "./queries";

const categories: Record<MatchItem["analysis"]["findings"][number]["gap_category"], string> = {
  supported_with_evidence: "Candidate-asserted; reference not independently verified",
  candidate_asserted_only: "Candidate-asserted only",
  not_documented_in_profile: "Not documented in profile",
  uncertain_requirement: "Uncertain requirement",
};

function Coverage({ label, value }: {
  label: string;
  value: MatchItem["analysis"]["mandatory_coverage"];
}) {
  return (
    <div className="match-summary-item">
      <h4 className="m-0 text-sm font-semibold">{label}</h4>
      <strong>{value.total === 0 ? "No classified requirements" : `${value.total} classified requirements`}</strong>
      <dl className="mt-3 grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 text-sm">
        <dt>Candidate-asserted with reference</dt><dd className="m-0 font-semibold">{value.supported_with_evidence}</dd>
        <dt>Candidate-asserted only</dt><dd className="m-0 font-semibold">{value.candidate_asserted_only}</dd>
        <dt>Not documented in profile</dt><dd className="m-0 font-semibold">{value.not_documented_in_profile}</dd>
        <dt>Uncertain</dt><dd className="m-0 font-semibold">{value.uncertain_requirement}</dd>
      </dl>
    </div>
  );
}

export function MatchView({ item, runId, detail = false }: { item: MatchItem; runId: string; detail?: boolean }) {
  const job = item.current_job;
  const sourceUrl = job?.source_url ? safeReferenceUrl(job.source_url) : null;
  return (
    <Card className="my-4 p-5 sm:p-6">
      {job ? (
        <>
          <div className="job-card-heading">
            <div className="min-w-0">
              {detail ? <h3 className="whitespace-pre-wrap">{job.title}</h3> : (
                <h3 className="whitespace-pre-wrap"><Link href={`/jobs/${encodeURIComponent(item.job_id)}?runId=${encodeURIComponent(runId)}`}>{job.title}</Link></h3>
              )}
              <p className="job-summary whitespace-pre-wrap">{job.organization}{job.location ? ` · ${job.location}` : ""}</p>
            </div>
            <Badge variant={job.status === "active" ? "default" : "secondary"}>{job.status}</Badge>
          </div>
          {item.snapshot_status !== job.status && <p>Current status differs from snapshot status.</p>}
          <p>Current catalog content may have changed since this analysis.</p>
          <details className="metadata-footer">
            <summary className="cursor-pointer font-semibold">Source and freshness details</summary>
            <dl className="mt-3 grid gap-x-3 gap-y-1 sm:grid-cols-[8rem_1fr]">
              <dt className="font-semibold">Provider</dt><dd className="m-0">{job.provider}</dd>
              <dt className="font-semibold">Source ID</dt><dd className="m-0">{job.source_id}</dd>
              <dt className="font-semibold">External ID</dt><dd className="m-0 whitespace-pre-wrap">{job.external_id}</dd>
              <dt className="font-semibold">First seen</dt><dd className="m-0"><time dateTime={job.first_seen_at}>{job.first_seen_at}</time></dd>
              <dt className="font-semibold">Last seen</dt><dd className="m-0"><time dateTime={job.last_seen_at}>{job.last_seen_at}</time></dd>
              <dt className="font-semibold">Source updated</dt><dd className="m-0">{job.source_updated_at ? <time dateTime={job.source_updated_at}>{job.source_updated_at}</time> : "Unknown"}</dd>
            </dl>
          </details>
          <p className="metadata-footer mt-0">{sourceUrl
            ? <a href={sourceUrl} target="_blank" rel="noopener noreferrer">Open source page</a>
            : "Source link unavailable"}</p>
        </>
      ) : <p>Current catalog data is unavailable.</p>}
      <section className="page-section" aria-label="Snapshot analysis">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h4 className="m-0 text-base font-semibold">Snapshot analysis</h4>
          <p className="m-0 text-sm text-slate-600">Rank: {item.rank}; snapshot status: {item.snapshot_status}</p>
        </div>
        <div className="match-summary-grid">
          <div className="match-summary-item">
            <span className="match-summary-label">Eligibility</span>
            <strong><Badge variant={item.eligibility === "eligible" ? "default" : "secondary"}>{item.eligibility}</Badge></strong>
            {item.eligibility === "unknown" && <p className="mb-0 mt-2 text-sm">Eligibility is unknown because this job source does not provide structured work-authorization or visa-sponsorship data; eligibility is never inferred from job descriptions.</p>}
          </div>
          <Coverage label="Mandatory coverage" value={item.analysis.mandatory_coverage} />
          <Coverage label="Preferred coverage" value={item.analysis.preferred_coverage} />
        </div>
        <p className="text-sm text-slate-600">Requirements with unknown priority: {item.analysis.unknown_priority_count}</p>
        <h4 className="text-base font-semibold">Findings</h4>
        {item.analysis.findings.length === 0 ? <p className="empty-state">No classified findings.</p> : (
          <ul className="space-y-2 pl-5">
            {item.analysis.findings.map((finding, index) => (
              <li className="rounded-md border border-ui-border bg-white px-3 py-2" key={`${finding.term_code}-${finding.priority}-${index}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <strong>{finding.term_code}</strong>
                  <Badge variant={finding.priority === "mandatory" ? "default" : "secondary"}>{finding.priority}</Badge>
                </div>
                <p className="mb-0 mt-1 text-sm text-slate-600">{categories[finding.gap_category]}</p>
              </li>
            ))}
          </ul>
        )}
        <p className="mb-0 mt-4 text-sm text-slate-600">Candidate assertions and evidence references are not independently verified.</p>
      </section>
    </Card>
  );
}
