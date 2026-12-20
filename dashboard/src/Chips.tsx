import {
  DECISION_LABELS,
  STATUS_LABELS,
  type DecisionKind,
  type Status,
} from "./api";

export function StatusChip({ status }: Readonly<{ status: Status }>) {
  return (
    <span className={`chip status-${status}`}>{STATUS_LABELS[status]}</span>
  );
}

export function DecisionChip({
  decision,
}: Readonly<{ decision: DecisionKind | null }>) {
  if (decision === null) return <span className="muted">None yet</span>;
  return (
    <span className={`chip decision-${decision}`}>
      {DECISION_LABELS[decision]}
    </span>
  );
}
