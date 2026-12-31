import { Badge } from "@/src/components/ui/badge";

export function StatusBadge({ state }: { state: "unconfirmed" | "candidate_confirmed" }) {
  return (
    <Badge variant={state === "candidate_confirmed" ? "default" : "secondary"}>
      {state === "candidate_confirmed" ? "Candidate confirmed" : "Unconfirmed"}
    </Badge>
  );
}
