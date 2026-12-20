import { useState } from "react";
import { Activity } from "./Activity";
import { DecisionChip, StatusChip } from "./Chips";
import { SignOff } from "./SignOff";
import { label, money, useApi, type Claim, type Policy } from "./api";

function Facts({ facts }: Readonly<{ facts: [string, string][] }>) {
  return (
    <dl className="facts">
      {facts.map(([term, value]) => (
        <div key={term}>
          <dt>{term}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function DecisionPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { decision, payment, sign_off } = claim;
  return (
    <section className="panel" aria-labelledby="decision-heading">
      <h2 id="decision-heading">Decision</h2>
      {decision === null ? (
        <p className="muted">The agent has not decided this claim yet.</p>
      ) : (
        <>
          <p className="decision-line">
            <DecisionChip decision={decision.decision} />
            <span className="mono payout">{money(decision.payout)}</span>
          </p>
          <p>{decision.reasons}</p>
          <Facts facts={[["Policy section", decision.policy_section]]} />
        </>
      )}
      <h3>Payment</h3>
      {payment ? (
        <p>
          Paid <span className="mono">{money(payment.amount)}</span>
          {sign_off ? ` after sign-off by ${sign_off.name}` : ""}.
        </p>
      ) : (
        <p className="muted">
          {claim.status === "awaiting_sign_off"
            ? "Held until a handler signs off."
            : "No payment."}
        </p>
      )}
    </section>
  );
}

function PolicyPanel({ policyId }: Readonly<{ policyId: string }>) {
  const { data: policy } = useApi<Policy>(`/api/policies/${policyId}`);
  if (!policy) return null;
  return (
    <section className="panel" aria-labelledby="policy-heading">
      <h2 id="policy-heading">Policy</h2>
      <Facts
        facts={[
          ["Policy", policy.policy_id],
          ["Plan", policy.plan_terms.name],
          [
            "Add-ons",
            policy.add_ons.length
              ? policy.add_ons.map(label).join(", ")
              : "None",
          ],
          ["Bought", policy.purchased_on],
          [
            "Trip",
            `${policy.trip.destination}, ${policy.trip.departs_on} to ${policy.trip.returns_on}`,
          ],
          ["Trip cost", money(policy.trip.trip_cost)],
          ["Travelers", policy.travelers.join(", ")],
        ]}
      />
    </section>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const [live, setLive] = useState(true);
  const {
    data: claim,
    error,
    reload,
  } = useApi<Claim>(`/api/claims/${claimId}`, live ? 2000 : 0);
  const working =
    claim?.status === "waiting" || claim?.status === "in_progress";
  if (claim && working !== live) setLive(working);

  if (error) return <p role="alert">Could not load claim {claimId}.</p>;
  if (!claim) return <p className="muted">Loading claim {claimId}</p>;

  return (
    <>
      <p>
        <a href="#/">Back to the queue</a>
      </p>
      <div className="title-row">
        <h1>
          <span className="mono">{claim.claim_id}</span> {claim.summary}
        </h1>
        <StatusChip status={claim.status} />
      </div>
      <div className="columns">
        <div className="stack">
          <section className="panel" aria-labelledby="story-heading">
            <h2 id="story-heading">The claim</h2>
            <Facts
              facts={[
                ["Type", label(claim.claim_type)],
                [
                  "Incident",
                  `${claim.incident_date}, ${claim.incident_location}`,
                ],
                ["Submitted", claim.submitted_on],
              ]}
            />
            <blockquote>{claim.story}</blockquote>
          </section>
          <section className="panel" aria-labelledby="items-heading">
            <h2 id="items-heading">Items claimed</h2>
            <table>
              <tbody>
                {claim.items.map((item) => (
                  <tr key={item.description}>
                    <td>{item.description}</td>
                    <td>{label(item.category)}</td>
                    <td className="mono number-cell">{money(item.amount)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row" colSpan={2}>
                    Total claimed
                  </th>
                  <td className="mono number-cell">
                    {money(claim.amount_claimed)}
                  </td>
                </tr>
              </tfoot>
            </table>
          </section>
          <section className="panel" aria-labelledby="documents-heading">
            <h2 id="documents-heading">Documents</h2>
            {claim.documents.map((document) => (
              <article key={document.name} className="document">
                <h3>{document.name}</h3>
                <p>{document.content}</p>
              </article>
            ))}
          </section>
        </div>
        <div className="stack">
          {claim.status === "awaiting_sign_off" && (
            <SignOff claim={claim} onSignedOff={reload} />
          )}
          <DecisionPanel claim={claim} />
          <PolicyPanel policyId={claim.policy_id} />
          <Activity claimId={claim.claim_id} live={live} />
        </div>
      </div>
    </>
  );
}
