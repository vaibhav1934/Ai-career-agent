"use client";

import { useState } from "react";
import { ErrorAlert } from "@/src/components/error-alert";
import { Badge } from "@/src/components/ui/badge";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import { safeReferenceUrl } from "@/src/lib/safe-url";
import type { Evidence, EvidenceCreate, ProfileActions } from "./use-profile";

const EVIDENCE_TYPES: EvidenceCreate["evidence_type"][] = [
  "resume_excerpt", "certificate_ref", "portfolio_url", "employment_record", "project_ref", "education_record",
];

function EvidenceForm({ evidence, state, onDone }: {
  evidence?: Evidence;
  state: ProfileActions;
  onDone?: () => void;
}) {
  const [type, setType] = useState<EvidenceCreate["evidence_type"]>(evidence?.evidence_type ?? "resume_excerpt");
  const [title, setTitle] = useState(evidence?.title ?? "");
  const [summary, setSummary] = useState(evidence?.summary ?? "");
  const [url, setUrl] = useState(evidence?.reference_url ?? "");
  const [error, setError] = useState<string | null>(null);
  return (
    <Card className={evidence ? "my-4" : "mb-5"}>
      <form onSubmit={(event) => {
        event.preventDefault();
        if (url && !safeReferenceUrl(url)) {
          setError("Enter a valid HTTPS reference URL without credentials.");
          return;
        }
        setError(null);
        const content = { evidence_type: type, title: title.trim(), summary: summary.trim() || null, reference_url: url || null };
        const request = evidence ? state.updateEvidence(evidence.id, content) : state.createEvidence(content);
        void request.then((success) => {
          if (success) {
            setTitle("");
            setSummary("");
            setUrl("");
            onDone?.();
          }
        });
      }}>
        <h3 className="m-0 text-base font-semibold">{evidence ? "Edit evidence reference" : "Add evidence reference"}</h3>
        <p className="text-sm text-slate-600">References only. Files are not uploaded or fetched, and a reference does not independently verify a claim.</p>
        <ErrorAlert message={error} />
        <div className="grid gap-x-5 sm:grid-cols-2">
          <label>Evidence type
            <select value={type} onChange={(event) => {
              const value = EVIDENCE_TYPES.find((item) => item === event.target.value);
              if (value) setType(value);
            }}>
              {EVIDENCE_TYPES.map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}
            </select>
          </label>
          <label>Evidence title <input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
        </div>
        <label>Evidence summary <textarea rows={3} maxLength={4000} value={summary} onChange={(e) => setSummary(e.target.value)} /></label>
        <label>Reference URL <input inputMode="url" value={url} maxLength={2048} onChange={(e) => setUrl(e.target.value)} /></label>
        <div className="form-actions">
          <Button type="submit" disabled={state.busy}>{evidence ? "Save evidence" : "Add evidence"}</Button>
          {state.busy && <span role="status">Saving evidence…</span>}
          {evidence && <Button type="button" variant="outline" onClick={onDone} disabled={state.busy}>Cancel editing</Button>}
        </div>
      </form>
    </Card>
  );
}

export function EvidenceSection({ state }: { state: ProfileActions }) {
  const [editing, setEditing] = useState<string | null>(null);
  return (
    <section>
      <div className="mb-3">
        <h2>Evidence references</h2>
        <p>Metadata only; files are not uploaded or fetched.</p>
      </div>
      <EvidenceForm state={state} />
      {state.evidence.length === 0 && <p className="empty-state">No evidence references have been added.</p>}
      {state.evidence.map((item) => {
        const safeUrl = item.reference_url ? safeReferenceUrl(item.reference_url) : null;
        return (
          <article key={item.id}>
            <div className="job-card-heading">
              <div>
                <p className="eyebrow">{item.evidence_type.replaceAll("_", " ")}</p>
                <h3>{item.title}</h3>
              </div>
              <Badge variant="secondary">Reference only</Badge>
            </div>
            {item.summary && <p className="whitespace-pre-wrap">{item.summary}</p>}
            {item.reference_url && <p>Reference: {safeUrl
              ? <a href={safeUrl} target="_blank" rel="noopener noreferrer">{item.reference_url}</a>
              : <span>{item.reference_url}</span>}</p>}
            <div className="form-actions">
              <Button variant="outline" size="sm" disabled={state.busy} onClick={() => setEditing(item.id)} aria-label={`Edit ${item.title}`}>Edit</Button>
              <Button variant="destructive" size="sm" disabled={state.busy} onClick={() => void state.deleteEvidence(item.id)} aria-label={`Delete ${item.title}`}>Delete</Button>
            </div>
            {editing === item.id && <EvidenceForm key={item.id} evidence={item} state={state} onDone={() => setEditing(null)} />}
          </article>
        );
      })}
      {state.moreEvidence && <Button variant="outline" disabled={state.busy} onClick={() => void state.loadMoreEvidence()}>Load more evidence</Button>}
    </section>
  );
}
