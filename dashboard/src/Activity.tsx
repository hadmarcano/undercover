import { useApi, type Step } from "./api";

const PREVIEW = 600;

function StepItem({ step }: Readonly<{ step: Step }>) {
  if (step.kind === "tool_call")
    return (
      <li className="step step-call">
        <span className="step-kind">Called</span>
        <code>{step.content}</code>
      </li>
    );
  if (step.kind === "tool_result") {
    const [tool, ...rest] = step.content.split(": ");
    const result = rest.join(": ");
    return (
      <li className="step step-result">
        <details>
          <summary>
            <span className="step-kind">Result</span> from <code>{tool}</code>
          </summary>
          <pre>
            {result.length > PREVIEW
              ? `${result.slice(0, PREVIEW)}...`
              : result}
          </pre>
        </details>
      </li>
    );
  }
  return (
    <li className="step step-reply">
      <span className="step-kind">Replied</span>
      <span>{step.content}</span>
    </li>
  );
}

export function Activity({
  claimId,
  live,
}: Readonly<{ claimId: string; live: boolean }>) {
  const { data: steps } = useApi<Step[]>(
    `/api/claims/${claimId}/steps`,
    live ? 2000 : 0,
  );
  return (
    <section className="panel" aria-labelledby="activity-heading">
      <h2 id="activity-heading">Agent activity</h2>
      {steps?.length ? (
        <ol className="steps" aria-label="Agent steps">
          {steps.map((step) => (
            <StepItem key={step.step_id} step={step} />
          ))}
        </ol>
      ) : (
        <p className="muted">The agent has not worked on this claim yet.</p>
      )}
    </section>
  );
}
