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
    <section>
      <h4>{label}</h4>
      <p>{value.total === 0 ? "No classified requirements" : `${value.total} classified requirements`}</p>
      <p>Candidate-asserted with reference: {value.supported_with_evidence}; candidate-asserted only: {value.candidate_asserted_only}; not documented in profile: {value.not_documented_in_profile}; uncertain: {value.uncertain_requirement}.</p>
    </section>
  );
}

export function MatchView({ item, runId, detail = false }: { item: MatchItem; runId: string; detail?: boolean }) {
  const job = item.current_job;
  const sourceUrl = job?.source_url ? safeReferenceUrl(job.source_url) : null;
  return (
    <Card>
      {job ? (
        <>
          {detail ? <h3 className="whitespace-pre-wrap">{job.title}</h3> : (
            <h3 className="whitespace-pre-wrap"><Link href={`/jobs/${encodeURIComponent(item.job_id)}?runId=${encodeURIComponent(runId)}`}>{job.title}</Link></h3>
          )}
          <p className="whitespace-pre-wrap">{job.organization}{job.location ? ` — ${job.location}` : ""}</p>
          <p>Current catalog status: <Badge>{job.status}</Badge></p>
          {item.snapshot_status !== job.status && <p>Current status differs from snapshot status.</p>}
          <p>Current catalog content may have changed since this analysis.</p>
          <dl>
            <dt>Provider</dt><dd>{job.provider}</dd>
            <dt>Source ID</dt><dd>{job.source_id}</dd>
            <dt>External ID</dt><dd className="whitespace-pre-wrap">{job.external_id}</dd>
            <dt>First seen</dt><dd><time dateTime={job.first_seen_at}>{job.first_seen_at}</time></dd>
            <dt>Last seen</dt><dd><time dateTime={job.last_seen_at}>{job.last_seen_at}</time></dd>
            <dt>Source updated</dt><dd>{job.source_updated_at ? <time dateTime={job.source_updated_at}>{job.source_updated_at}</time> : "Unknown"}</dd>
          </dl>
          <p>{sourceUrl ? <a href={sourceUrl} target="_blank" rel="noopener noreferrer">Open source page</a> : "Source link unavailable"}</p>
        </>
      ) : <p>Current catalog data is unavailable.</p>}
      <h4>Snapshot analysis</h4>
      <p>Rank: {item.rank}; snapshot status: {item.snapshot_status}</p>
      <p>Eligibility: <Badge>{item.eligibility}</Badge></p>
      {item.eligibility === "unknown" && <p>Eligibility is unknown; authorization and sponsorship are not inferred.</p>}
      <Coverage label="Mandatory coverage" value={item.analysis.mandatory_coverage} />
      <Coverage label="Preferred coverage" value={item.analysis.preferred_coverage} />
      <p>Requirements with unknown priority: {item.analysis.unknown_priority_count}</p>
      <h4>Findings</h4>
      {item.analysis.findings.length === 0 ? <p>No classified findings.</p> : (
        <ul>{item.analysis.findings.map((finding, index) => (
          <li key={`${finding.term_code}-${finding.priority}-${index}`}>
            {finding.term_code} ({finding.priority}): {categories[finding.gap_category]}
          </li>
        ))}</ul>
      )}
      <p>Candidate assertions and evidence references are not independently verified.</p>
    </Card>
  );
}
