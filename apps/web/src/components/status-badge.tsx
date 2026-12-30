export function StatusBadge({ state }: { state: "unconfirmed" | "candidate_confirmed" }) {
  return <strong>{state === "candidate_confirmed" ? "Candidate confirmed" : "Unconfirmed"}</strong>;
}
