"use client";

import { useState } from "react";
import { ErrorAlert } from "@/src/components/error-alert";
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
      <h3>{evidence ? "Edit evidence" : "Add evidence"}</h3>
      <ErrorAlert message={error} />
      <label>Evidence type
        <select value={type} onChange={(event) => {
          const value = EVIDENCE_TYPES.find((item) => item === event.target.value);
          if (value) setType(value);
        }}>
          {EVIDENCE_TYPES.map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}
        </select>
      </label>
      <label>Evidence title <input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
      <label>Evidence summary <textarea maxLength={4000} value={summary} onChange={(e) => setSummary(e.target.value)} /></label>
      <label>Reference URL <input value={url} maxLength={2048} onChange={(e) => setUrl(e.target.value)} /></label>
      <button type="submit" disabled={state.busy}>{evidence ? "Save evidence" : "Add evidence"}</button>
      {evidence && <button type="button" onClick={onDone} disabled={state.busy}>Cancel editing</button>}
    </form>
  );
}

export function EvidenceSection({ state }: { state: ProfileActions }) {
  const [editing, setEditing] = useState<string | null>(null);
  return (
    <section>
      <h2>Evidence metadata</h2>
      <p>References only; files are not uploaded or fetched.</p>
      <EvidenceForm state={state} />
      {state.evidence.map((item) => {
        const safeUrl = item.reference_url ? safeReferenceUrl(item.reference_url) : null;
        return (
          <article key={item.id}>
            <h3>{item.title}</h3>
            <p>{item.evidence_type.replaceAll("_", " ")}</p>
            {item.summary && <p>{item.summary}</p>}
            {item.reference_url && <p>Reference: {safeUrl
              ? <a href={safeUrl} target="_blank" rel="noopener noreferrer">{item.reference_url}</a>
              : <span>{item.reference_url}</span>}</p>}
            <button type="button" disabled={state.busy} onClick={() => setEditing(item.id)} aria-label={`Edit ${item.title}`}>Edit</button>{" "}
            <button type="button" disabled={state.busy} onClick={() => void state.deleteEvidence(item.id)} aria-label={`Delete ${item.title}`}>Delete</button>
            {editing === item.id && <EvidenceForm key={item.id} evidence={item} state={state} onDone={() => setEditing(null)} />}
          </article>
        );
      })}
      {state.moreEvidence && <button type="button" disabled={state.busy} onClick={() => void state.loadMoreEvidence()}>Load more evidence</button>}
    </section>
  );
}
