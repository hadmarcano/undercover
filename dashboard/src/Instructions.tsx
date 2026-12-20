import { useApi } from "./api";

export function Instructions() {
  const { data, error } = useApi<{ content: string }>("/api/instructions");

  if (error) return <p role="alert">Could not load the instructions.</p>;
  return (
    <>
      <h1>Agent instructions</h1>
      <p className="muted">
        The instructions the UnderCover Agent follows on every claim. They are
        read only.
      </p>
      <section className="panel">
        <pre className="instructions">{data?.content}</pre>
      </section>
    </>
  );
}
