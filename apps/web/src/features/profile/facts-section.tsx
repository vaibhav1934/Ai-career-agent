"use client";

import { useState } from "react";
import { StatusBadge } from "@/src/components/status-badge";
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
      <h3>{fact ? "Edit fact" : "Add fact"}</h3>
      <label>Fact type
        <select value={type} onChange={(event) => {
          const value = FACT_TYPES.find((item) => item === event.target.value);
          if (value) setType(value);
        }}>
          {FACT_TYPES.map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}
        </select>
      </label>
      <label>Fact label <input required maxLength={200} value={label} onChange={(e) => setLabel(e.target.value)} /></label>
      <label>Fact detail <textarea maxLength={4000} value={detail} onChange={(e) => setDetail(e.target.value)} /></label>
      {fact && (
        <>
          <p>Editing content changes a candidate-confirmed fact to unconfirmed unless you explicitly reconfirm it.</p>
          <label><input type="checkbox" checked={reconfirm} onChange={(e) => setReconfirm(e.target.checked)} /> Reconfirm this content</label>
        </>
      )}
      <button type="submit" disabled={state.busy}>{fact ? "Save fact" : "Add fact"}</button>
      {fact && <button type="button" onClick={onDone} disabled={state.busy}>Cancel editing</button>}
    </form>
  );
}

export function FactsSection({ state }: { state: ProfileActions }) {
  const [editing, setEditing] = useState<string | null>(null);
  return (
    <section>
      <h2>Facts</h2>
      <p>Candidate confirmation is your assertion; it is not independent verification. Linking evidence never confirms a fact.</p>
      <FactForm state={state} />
      {state.facts.map((fact) => (
        <article key={fact.id}>
          <h3>{fact.label}</h3>
          <p>{fact.fact_type.replaceAll("_", " ")} — <StatusBadge state={fact.confirmation_state} /></p>
          {fact.detail && <p>{fact.detail}</p>}
          <p>Provenance: {fact.provenance.replaceAll("_", " ")}</p>
          <button type="button" disabled={state.busy} onClick={() => setEditing(fact.id)} aria-label={`Edit ${fact.label}`}>Edit</button>{" "}
          <button type="button" disabled={state.busy} onClick={() => void state.deleteFact(fact.id)} aria-label={`Delete ${fact.label}`}>Delete</button>{" "}
          <button type="button" disabled={state.busy} onClick={() => void state.updateFact(fact.id, {
            confirmation_state: fact.confirmation_state === "unconfirmed" ? "candidate_confirmed" : "unconfirmed",
          })}>
            {fact.confirmation_state === "unconfirmed" ? "Confirm fact" : "Mark unconfirmed"}
          </button>
          {editing === fact.id && <FactForm key={fact.id} fact={fact} state={state} onDone={() => setEditing(null)} />}
          <FactLinks fact={fact} state={state} />
        </article>
      ))}
      {state.moreFacts && <button type="button" disabled={state.busy} onClick={() => void state.loadMoreFacts()}>Load more facts</button>}
    </section>
  );
}
