import { DecisionChip, StatusChip } from "./Chips";
import {
  STATUS_LABELS,
  label,
  money,
  useApi,
  type ClaimSummary,
  type Status,
} from "./api";

const STATUSES: Status[] = [
  "waiting",
  "in_progress",
  "awaiting_sign_off",
  "decided",
];

export function Queue() {
  const { data: claims, error } = useApi<ClaimSummary[]>("/api/claims", 3000);

  if (error) return <p role="alert">Could not load the queue.</p>;
  if (!claims) return <p className="muted">Loading the queue</p>;

  return (
    <>
      <h1>Claims queue</h1>
      <ul className="counts" aria-label="Claims by status">
        {STATUSES.map((status) => (
          <li key={status} className={`count status-${status}`}>
            <span className="number">
              {claims.filter((c) => c.status === status).length}
            </span>
            <span>{STATUS_LABELS[status]}</span>
          </li>
        ))}
      </ul>
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th scope="col">Claim</th>
              <th scope="col">Customer</th>
              <th scope="col">Type</th>
              <th scope="col">Submitted</th>
              <th scope="col" className="number-cell">
                Claimed
              </th>
              <th scope="col">Status</th>
              <th scope="col">Decision</th>
              <th scope="col" className="number-cell">
                Payout
              </th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.claim_id}>
                <td>
                  <a className="mono" href={`#/claims/${claim.claim_id}`}>
                    {claim.claim_id}
                  </a>
                </td>
                <td>{claim.customer_name}</td>
                <td>{label(claim.claim_type)}</td>
                <td className="mono">{claim.submitted_on}</td>
                <td className="mono number-cell">
                  {money(claim.amount_claimed)}
                </td>
                <td>
                  <StatusChip status={claim.status} />
                </td>
                <td>
                  <DecisionChip decision={claim.decision} />
                </td>
                <td className="mono number-cell">
                  {claim.payout === null ? "" : money(claim.payout)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
