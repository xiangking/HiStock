import CommonAgentArea from "./agent/components/agent-view/common-agent-area";
import { useTranslation } from "react-i18next";

/**
 * Research feature page - internally uses ResearchAgent
 */
export default function ResearchFeature() {
    const { t } = useTranslation();

    return (
        <main className="relative flex flex-1 flex-col overflow-hidden">
            <CommonAgentArea
                agentName="ResearchAgent"
                titleOverride={t("research.title")}
                hideTags
                hideFactors
                configPath="/research/config"
            />
        </main>
    );
}
