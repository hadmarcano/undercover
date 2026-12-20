import { useState, type SyntheticEvent } from "react";
import { money, request, useApi, type Claim, type Handler } from "./api";

export function SignOff({
  claim,
  onSignedOff,
}: Readonly<{ claim: Claim; onSignedOff: () => void }>) {
  const { data: handlers } = useApi<Handler[]>("/api/handlers");
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState<string>();

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    request(`/api/claims/${claim.claim_id}/sign-off`, {
      handler_id: handlerId,
    }).then(onSignedOff, () => {
      setError("The sign-off did not go through. Please try again.");
    });
  };

  return (
    <section className="panel sign-off" aria-labelledby="sign-off-heading">
      <h2 id="sign-off-heading">Sign-off needed</h2>
      <p>
        The payout of{" "}
        <span className="mono">{money(claim.decision?.payout ?? 0)}</span> is
        over the $1,000.00 limit. A handler must sign off before it is paid.
      </p>
      <form onSubmit={submit}>
        <label htmlFor="handler">Handler</label>
        <select
          id="handler"
          value={handlerId}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          <option value="">Choose your name</option>
          {handlers?.map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}
            </option>
          ))}
        </select>
        <button type="submit" disabled={handlerId === ""}>
          Sign off and pay
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
