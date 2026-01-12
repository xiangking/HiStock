import { Reorder } from "framer-motion";
import { Plus } from "lucide-react";
import {
  type FC,
  type HTMLAttributes,
  memo,
  type ReactNode,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import { NavLink, useLocation } from "react-router";
import { useGetAgentList } from "@/api/agent";
import {
  Boardroom,
  Conversation,
  Logo,
  Market,
  NewsPush,
  Ranking,
  ResearchReport,
  Setting,
  StrategyAgent,
} from "@/assets/svg";
import { Separator } from "@/components/ui/separator";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import AppConversationSheet from "@/components/histock/app/app-conversation-sheet";
import AgentAvatar from "@/components/histock/icon/agent-avatar";
import SvgIcon from "@/components/histock/icon/svg-icon";
import { cn } from "@/lib/utils";

interface SidebarItemProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  onClick?: () => void;
  className?: string;
  type?: "button" | "agent";
}

interface SidebarProps {
  children: ReactNode;
  className?: string;
}

interface SidebarHeaderProps {
  children: ReactNode;
  className?: string;
}

interface SidebarContentProps {
  children: ReactNode;
  className?: string;
}

interface SidebarFooterProps {
  children: ReactNode;
  className?: string;
}

interface SidebarMenuProps {
  children: ReactNode;
  className?: string;
}

const Sidebar: FC<SidebarProps> = ({ children, className }) => {
  return (
    <div className={cn("flex w-16 flex-col items-center bg-muted", className)}>
      {children}
    </div>
  );
};

const SidebarHeader: FC<SidebarHeaderProps> = ({ children, className }) => {
  return <div className={cn("px-4 pt-5 pb-3", className)}>{children}</div>;
};

const SidebarContent: FC<SidebarContentProps> = ({ children, className }) => {
  return (
    <div className={cn("flex w-full flex-1 flex-col gap-3 overflow-y-auto min-h-0", className)}>
      {children}
    </div>
  );
};

const SidebarFooter: FC<SidebarFooterProps> = ({ children, className }) => {
  return (
    <div className={cn("flex flex-col gap-3 pb-4", className)}>{children}</div>
  );
};

const SidebarMenu: FC<SidebarMenuProps> = ({ children, className }) => {
  return (
    <div className={cn("flex flex-col items-center gap-3", className)}>
      {children}
    </div>
  );
};

const SidebarMenuItem: FC<SidebarItemProps> = ({
  children,
  onClick,
  className,
  type = "button",
  ...props
}) => {
  return (
    <div
      onClick={onClick}
      onDragStart={(e) => e.preventDefault()} // Prevent native drag interference
      className={cn(
        "box-border flex size-10 items-center justify-center rounded-full",
        "cursor-pointer transition-all select-none", // select-none helps with dnd
        type === "button" && [
          "bg-muted p-3 text-muted-foreground",
          "hover:data-[active=false]:bg-accent hover:data-[active=false]:text-accent-foreground",
          "data-[active=true]:bg-primary data-[active=true]:text-primary-foreground",
        ],
        type === "agent" && [
          "box-border border border-border bg-background",
          "hover:data-[active=false]:border-ring/50",
          "data-[active=true]:border-primary data-[active=true]:shadow-[0_4px_12px_0_rgba(0,0,0,0.25)]",
        ],
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
};

const DEFAULT_TOP_NAV_ORDER = ["home", "strategy", "news", "research", "market"];

const AppSidebar: FC = () => {
  const { t } = useTranslation();
  const pathArray = useLocation().pathname.split("/");

  // --- State for Persistence ---
  const [topNavOrder, setTopNavOrder] = useState<string[]>(() => {
    try {
      const stored = localStorage.getItem("sidebar_top_nav_order_v1");
      return stored ? JSON.parse(stored) : DEFAULT_TOP_NAV_ORDER;
    } catch {
      return DEFAULT_TOP_NAV_ORDER;
    }
  });

  const [hiddenAgents, setHiddenAgents] = useState<string[]>(() => {
    try {
      const stored = localStorage.getItem("sidebar_hidden_agents");
      return stored ? JSON.parse(stored) : [];
    } catch {
      return [];
    }
  });

  // Listen for visibility changes from other components
  useEffect(() => {
    const handleVisibilityChange = () => {
      try {
        const stored = localStorage.getItem("sidebar_hidden_agents");
        setHiddenAgents(stored ? JSON.parse(stored) : []);
      } catch { }
    };
    window.addEventListener("sidebar-visibility-change", handleVisibilityChange);
    return () => window.removeEventListener("sidebar-visibility-change", handleVisibilityChange);
  }, []);

  const [agentOrder, setAgentOrder] = useState<string[]>(() => {
    try {
      const stored = localStorage.getItem("sidebar_agent_order");
      return stored ? JSON.parse(stored) : [];
    } catch {
      return [];
    }
  });

  // Persist changes
  useEffect(() => {
    localStorage.setItem("sidebar_top_nav_order_v1", JSON.stringify(topNavOrder));
  }, [topNavOrder]);

  useEffect(() => {
    localStorage.setItem("sidebar_agent_order", JSON.stringify(agentOrder));
  }, [agentOrder]);

  // --- Helper to verify active route ---
  const prefix = useMemo(() => {
    const subPath = pathArray[1] ?? "";
    switch (subPath) {
      case "agent":
        return `/${subPath}/${pathArray[2]}`;
      default:
        return `/${subPath}`;
    }
  }, [pathArray]);
  const verifyActive = (to: string) => prefix === to;

  // --- Nav Items Definition ---
  const navItemsMap = useMemo(() => {
    return {
      home: { id: "home", icon: Logo, label: t("nav.home"), to: "/home" },
      strategy: { id: "strategy", icon: Boardroom, label: t("nav.strategy"), to: "/boardroom" },
      market: { id: "market", icon: Market, label: t("nav.market"), to: "/market" },
      news: { id: "news", icon: NewsPush, label: t("nav.news"), to: "/news" },
      research: { id: "research", icon: ResearchReport, label: t("nav.research"), to: "/research" },
    };
  }, [t]);

  // Construct ordered list for top nav
  const orderedTopNavItems = useMemo(() => {
    // 1. Start with saved order
    const items = topNavOrder
      .map((id) => navItemsMap[id as keyof typeof navItemsMap])
      .filter(Boolean); // Filter out invalid IDs

    // 2. Add any missing defaults to the end (in case of new features)
    DEFAULT_TOP_NAV_ORDER.forEach((id) => {
      if (!topNavOrder.includes(id)) {
        items.push(navItemsMap[id as keyof typeof navItemsMap]);
      }
    });

    return items;
  }, [topNavOrder, navItemsMap]);

  // Config items (fixed at bottom)
  const configItems = useMemo(() => [
    { id: "setting", icon: Setting, label: t("nav.setting"), to: "/setting" },
  ], [t]);


  // --- Agents Logic ---
  const { data: rawAgentList } = useGetAgentList({ enabled_only: "true" });

  // Compute ordered agent list
  const orderedAgentItems = useMemo(() => {
    if (!rawAgentList) return [];

    const FEATURE_AGENTS = ["NewsAgent", "ResearchAgent", "FactorAgent"];
    const validAgents = rawAgentList
      .filter((agent) => !FEATURE_AGENTS.includes(agent.agent_name))
      .filter((agent) => !hiddenAgents.includes(agent.agent_name))
      .map(agent => ({
        id: agent.agent_name,
        label: agent.display_name,
        to: `/agent/${agent.agent_name}`,
      }));

    const validAgentIds = new Set(validAgents.map(a => a.id));

    // 1. Start with saved order, filtering for currently valid agents
    const ordered = agentOrder
      .filter(id => validAgentIds.has(id))
      .map(id => validAgents.find(a => a.id === id)!);

    // 2. Append new agents that aren't in the saved order
    validAgents.forEach(agent => {
      if (!agentOrder.includes(agent.id)) {
        ordered.push(agent);
      }
    });

    return ordered;
  }, [rawAgentList, agentOrder]);

  // Update agent order state if new agents appear (to include them in future saves)
  // We only run this when the list length changes or contents mismatch significantly to avoid loops
  useEffect(() => {
    const currentIds = orderedAgentItems.map(a => a.id);
    // Rough check if we need to update state (e.g. initial load or new agent added)
    if (JSON.stringify(currentIds) !== JSON.stringify(agentOrder)) {
      // If we have more/different valid agents than in state, update state
      // logic: if every item in currentIds is in agentOrder and lengths match, no update.
      // merging is handled in storage logic above, so here we just sync back "canonical" order including news
      if (currentIds.length > 0) {
        setAgentOrder(currentIds);
      }
    }
  }, [orderedAgentItems]); // Be careful with dependency loop here.


  return (
    <Sidebar>
      <SidebarHeader>
        {/* Top Nav Reorder Group */}
        <Reorder.Group
          axis="y"
          values={topNavOrder}
          onReorder={setTopNavOrder}
          className="flex flex-col items-center gap-3"
        >
          {orderedTopNavItems.map((item) => (
            <Reorder.Item
              key={item.id}
              value={item.id}
              className="w-full flex justify-center"
              whileDrag={{ scale: 1.1 }}
            >
              <NavLink to={item.to}>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <SidebarMenuItem
                      aria-label={item.label}
                      data-active={verifyActive(item.to)}
                      className="p-2"
                    >
                      <SvgIcon name={item.icon} />
                    </SidebarMenuItem>
                  </TooltipTrigger>
                  <TooltipContent side="right">{item.label}</TooltipContent>
                </Tooltip>
              </NavLink>
            </Reorder.Item>
          ))}
        </Reorder.Group>

        <AppConversationSheet>
          <div className="flex justify-center w-full mt-3">
            <SidebarMenuItem className="cursor-pointer p-2">
              <SvgIcon name={Conversation} className="size-6" />
            </SidebarMenuItem>
          </div>
        </AppConversationSheet>
      </SidebarHeader>

      <Separator className="w-10! bg-border" />

      <SidebarContent>
        {/* Agents Reorder Group */}
        <Reorder.Group
          axis="y"
          values={agentOrder} // This drives the order
          onReorder={setAgentOrder}
          className="flex flex-col items-center gap-3 py-3"
        >
          {orderedAgentItems.map((item) => (
            <Reorder.Item
              key={item.id}
              value={item.id}
              className="w-full flex justify-center"
              whileDrag={{ scale: 1.1 }}
            >
              <NavLink to={item.to}>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <SidebarMenuItem
                      type="agent"
                      aria-label={item.label}
                      data-active={verifyActive(item.to)}
                    >
                      <AgentAvatar agentName={item.id} />
                    </SidebarMenuItem>
                  </TooltipTrigger>
                  <TooltipContent side="right">{item.label}</TooltipContent>
                </Tooltip>
              </NavLink>
            </Reorder.Item>
          ))}
        </Reorder.Group>

        <div className="flex justify-center w-full pb-3">
          <NavLink to="/setting/masters?action=create">
            <Tooltip>
              <TooltipTrigger asChild>
                <div
                  className={cn(
                    "box-border flex size-10 items-center justify-center rounded-full",
                    "cursor-pointer transition-all select-none",
                    "border border-dashed border-border bg-transparent hover:bg-muted text-muted-foreground hover:text-foreground"
                  )}
                >
                  <Plus size={20} />
                </div>
              </TooltipTrigger>
              <TooltipContent side="right">{t("agent.createMaster", "Create Master Agent")}</TooltipContent>
            </Tooltip>
          </NavLink>
        </div>
      </SidebarContent>

      <SidebarFooter className="mt-auto pt-3">
        <SidebarMenu>
          {configItems.map((item) => (
            <NavLink key={item.id} to={item.to}>
              <SidebarMenuItem
                aria-label={item.label}
                data-active={verifyActive(item.to)}
                className="p-2"
              >
                <SvgIcon name={item.icon} />
              </SidebarMenuItem>
            </NavLink>
          ))}
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
};

export default memo(AppSidebar);

