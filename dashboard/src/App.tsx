import { useSyncExternalStore } from "react";
import { AgentPage } from "./AgentPage";
import { ClaimPage } from "./ClaimPage";
import { QueuePage } from "./QueuePage";

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => {
    window.removeEventListener("hashchange", onChange);
  };
}

function Page({ route }: Readonly<{ route: string }>) {
  if (route === "#/agent") return <AgentPage />;
  if (route.startsWith("#/claims/")) {
    const claimId = route.slice("#/claims/".length);
    return <ClaimPage key={claimId} claimId={claimId} />;
  }
  return <QueuePage />;
}

export function App() {
  const route = useSyncExternalStore(subscribe, () => window.location.hash);
  const onAgentPage = route === "#/agent";

  return (
    <>
      <nav>
        <a className="brand" href="#/">
          UnderCover
        </a>
        <a href="#/" aria-current={onAgentPage ? undefined : "page"}>
          Queue
        </a>
        <a href="#/agent" aria-current={onAgentPage ? "page" : undefined}>
          Agent
        </a>
      </nav>
      <main>
        <Page route={route} />
      </main>
    </>
  );
}
