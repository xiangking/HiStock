import { MessageCircle, Settings, Pin, PinOff } from "lucide-react";
import { type FC, memo, useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import TagGroups from "@/components/histock/button/tag-groups";
import AgentAvatar from "@/components/histock/icon/agent-avatar";
import type { AgentInfo } from "@/types/agent";

interface ChatConversationHeaderProps {
  agent: AgentInfo;
  titleOverride?: string;
  hideTags?: boolean;
  hideActions?: boolean;
  configPath?: string;
}

const ChatConversationHeader: FC<ChatConversationHeaderProps> = ({
  agent,
  titleOverride,
  hideTags = false,
  hideActions = false,
  configPath: propsConfigPath,
}) => {
  const { t } = useTranslation();

  // For master agents, settings button should point to the general master settings page
  const isMaster = agent.agent_metadata?.is_master;
  const configPath = propsConfigPath || (isMaster ? "/setting/masters" : "./config");

  const [isPinned, setIsPinned] = useState(true);

  useEffect(() => {
    try {
      const hidden = JSON.parse(localStorage.getItem("sidebar_hidden_agents") || "[]");
      setIsPinned(!hidden.includes(agent.agent_name));
    } catch {
      setIsPinned(true);
    }
  }, [agent.agent_name]);

  const togglePin = () => {
    try {
      const hidden = JSON.parse(localStorage.getItem("sidebar_hidden_agents") || "[]") as string[];
      let newHidden;
      if (isPinned) {
        newHidden = [...hidden, agent.agent_name];
      } else {
        newHidden = hidden.filter((n: string) => n !== agent.agent_name);
      }
      localStorage.setItem("sidebar_hidden_agents", JSON.stringify(newHidden));
      setIsPinned(!isPinned);
      window.dispatchEvent(new Event("sidebar-visibility-change"));
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <header className="flex w-full items-center justify-between p-6">
      <div className="flex items-center gap-2">
        {/* Agent Avatar */}
        <AgentAvatar agentName={agent.agent_name} className="size-14" />

        {/* Agent Info */}
        <div className="flex flex-col gap-1.5">
          <h1 className="font-semibold text-foreground text-lg">
            {titleOverride || agent.display_name}
          </h1>
          {!hideTags && <TagGroups tags={agent.agent_metadata.tags} />}
        </div>
      </div>

      {/* Action buttons */}
      {!hideActions && (
        <div className="flex items-center gap-2.5">
          <Link to=".">
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="secondary"
                  className="size-8 cursor-pointer rounded-lg hover:bg-muted"
                  size="icon"
                >
                  <MessageCircle size={16} className="text-foreground" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>{t("chat.newConversation")}</TooltipContent>
            </Tooltip>
          </Link>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="secondary"
                className="size-8 cursor-pointer rounded-lg hover:bg-muted"
                size="icon"
                onClick={togglePin}
              >
                {isPinned ? (
                  <Pin size={16} className="text-foreground fill-current rotate-45" />
                ) : (
                  <PinOff size={16} className="text-muted-foreground" />
                )}
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              {isPinned ? t("chat.unpinFromSidebar", "Unpin from Sidebar") : t("chat.pinToSidebar", "Pin to Sidebar")}
            </TooltipContent>
          </Tooltip>
          <Link to={configPath}>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="secondary"
                  className="size-8 cursor-pointer rounded-lg hover:bg-muted"
                  size="icon"
                >
                  <Settings size={16} className="text-foreground" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>{t("chat.settings")}</TooltipContent>
            </Tooltip>
          </Link>
        </div>
      )}
    </header>
  );
};

export default memo(ChatConversationHeader);
