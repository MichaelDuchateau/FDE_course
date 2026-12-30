import { Loading } from "./Loading";
import { Markdown } from "./Markdown";
import { useApi } from "./useApi";

export function AgentPage() {
  const { data, failed } = useApi<{ text: string }>("/instructions");

  return (
    <>
      <h1>Agent instructions</h1>
      <p>
        The UnderCover Agent follows these instructions on every claim. They are
        read only.
      </p>
      {(failed || !data) && <Loading failed={failed} />}
      {data && (
        <section className="panel">
          <Markdown text={data.text} />
        </section>
      )}
    </>
  );
}
