import { Navigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import type { Route } from "./+types/chat";
import CommonAgentArea from "./components/agent-view/common-agent-area";

export default function AgentChat() {
  const { agentName } = useParams<Route.LoaderArgs["params"]>();
  const { t } = useTranslation();

  if (!agentName) return <Navigate to="/" replace />;

  // Special handling for feature agents - hide tags and actions, use custom title
  const isNewsAgent = agentName === "NewsAgent";
  const isResearchAgent = agentName === "ResearchAgent";
  const isFactorAgent = agentName === "FactorAgent";
  const isHiStockAgent = agentName === "HiStockAgent";
  const isFeatureAgent = isNewsAgent || isResearchAgent || isFactorAgent || isHiStockAgent;

  const getTitle = () => {
    if (isNewsAgent) return t("news.title");
    if (isResearchAgent) return t("research.title");
    return undefined;
  };

  return (
    <main className="relative flex flex-1 flex-col overflow-hidden">
      <CommonAgentArea
        agentName={agentName}
        titleOverride={getTitle()}
        hideTags={isFeatureAgent}
        hideFactors={isNewsAgent || isResearchAgent}
        hideActions={isNewsAgent || isResearchAgent}
      />
    </main>
  );
}

