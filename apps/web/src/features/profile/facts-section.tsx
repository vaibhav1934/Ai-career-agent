"use client";

import { useState } from "react";
import { StatusBadge } from "@/src/components/status-badge";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import { FactLinks } from "./fact-links";
import type { Fact, FactCreate, ProfileActions } from "./use-profile";

const FACT_TYPES: FactCreate["fact_type"][] = [
  "skill", "experience", "education", "certification", "project", "work_authorization", "language",
];

function FactForm({ fact, state, onDone }: {
  fact?: Fact;
  state: ProfileActions;
  onDone?: () => void;
}) {
  const [type, setType] = useState<FactCreate["fact_type"]>(fact?.fact_type ?? "skill");
  const [label, setLabel] = useState(fact?.label ?? "");
  const [detail, setDetail] = useState(fact?.detail ?? "");
  const [reconfirm, setReconfirm] = useState(false);

  return (
    <Card className={fact ? "my-4" : "mb-5"}>
      <form onSubmit={(event) => {
        event.preventDefault();
        const content = { fact_type: type, label: label.trim(), detail: detail.trim() || null };
        const request = fact
          ? state.updateFact(fact.id, { ...content, ...(reconfirm ? { confirmation_state: "candidate_confirmed" as const } : {}) })
          : state.createFact({ ...content, provenance: "candidate_entered" });
        void request.then((success) => {
          if (success) {
            setLabel("");
            setDetail("");
            setReconfirm(false);
            onDone?.();
          }
        });
      }}>
        <h3 className="m-0 text-base font-semibold">{fact ? "Edit fact" : "Add a candidate fact"}</h3>
        <div className="grid gap-x-5 sm:grid-cols-2">
          <label>Fact type
            <select value={type} onChange={(event) => {
              const value = FACT_TYPES.find((item) => item === event.target.value);
              if (value) setType(value);
            }}>
              {FACT_TYPES.map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}
            </select>
          </label>
          <label>Fact label <input required maxLength={200} value={label} onChange={(e) => setLabel(e.target.value)} /></label>
        </div>
        <label>Fact detail <textarea rows={3} maxLength={4000} value={detail} onChange={(e) => setDetail(e.target.value)} /></label>
        {fact && (
          <>
            <p className="text-sm text-slate-600">Editing content changes a candidate-confirmed fact to unconfirmed unless you explicitly reconfirm it.</p>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={reconfirm} onChange={(e) => setReconfirm(e.target.checked)} />
              Reconfirm this content
            </label>
          </>
        )}
        <div className="form-actions">
          <Button type="submit" disabled={state.busy}>{fact ? "Save fact" : "Add fact"}</Button>
          {state.busy && <span role="status">Saving fact…</span>}
          {fact && <Button type="button" variant="outline" onClick={onDone} disabled={state.busy}>Cancel editing</Button>}
        </div>
      </form>
    </Card>
  );
}

export function FactsSection({ state }: { state: ProfileActions }) {
  const [editing, setEditing] = useState<string | null>(null);
  return (
    <section>
      <div className="mb-3">
        <h2>Facts</h2>
        <p>Candidate confirmation is your assertion; it is not independent verification. Linking evidence never confirms a fact.</p>
      </div>
      <FactForm state={state} />
      {state.facts.length === 0 && <p className="empty-state">No facts have been added. Use the form above to record a profile detail you can confirm.</p>}
      {state.facts.map((fact) => (
        <article className="fact-card" key={fact.id}>
          <div className="job-card-heading">
            <div>
              <p className="eyebrow">{fact.fact_type.replaceAll("_", " ")}</p>
              <h3>{fact.label}</h3>
            </div>
            <StatusBadge state={fact.confirmation_state} />
          </div>
          {fact.detail && <p className="my-3 whitespace-pre-wrap text-slate-700">{fact.detail}</p>}
          <p className="text-sm text-slate-600">Provenance: {fact.provenance.replaceAll("_", " ")}</p>
          <div className="form-actions">
            <Button variant="outline" size="sm" disabled={state.busy} onClick={() => setEditing(fact.id)} aria-label={`Edit ${fact.label}`}>Edit</Button>
            <Button variant="destructive" size="sm" disabled={state.busy} onClick={() => void state.deleteFact(fact.id)} aria-label={`Delete ${fact.label}`}>Delete</Button>
            <Button variant="secondary" size="sm" disabled={state.busy} onClick={() => void state.updateFact(fact.id, {
              confirmation_state: fact.confirmation_state === "unconfirmed" ? "candidate_confirmed" : "unconfirmed",
            })}>
              {fact.confirmation_state === "unconfirmed" ? "Confirm fact" : "Mark unconfirmed"}
            </Button>
          </div>
          {editing === fact.id && <FactForm key={fact.id} fact={fact} state={state} onDone={() => setEditing(null)} />}
          <FactLinks fact={fact} state={state} />
        </article>
      ))}
      {state.moreFacts && <Button variant="outline" disabled={state.busy} onClick={() => void state.loadMoreFacts()}>Load more facts</Button>}
    </section>
  );
}
