import { MoreVertical, Trash2 } from "lucide-react";
import type { FC, ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, useNavigate, useSearchParams } from "react-router";
import {
  useDeleteConversation,
  useGetConversationList,
} from "@/api/conversation";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  SidebarMenu,
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import AgentAvatar from "@/components/histock/icon/agent-avatar";
import { TIME_FORMATS, TimeUtils } from "@/lib/time";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";

const AppConversationSheet: FC<{ children: ReactNode }> = ({ children }) => {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const currentConversationId = searchParams.get("id") ?? "";
  const navigate = useNavigate();

  const { data: conversations = [], isLoading } = useGetConversationList();
  const { mutateAsync: deleteConversation } = useDeleteConversation();

  const handleClearAll = async () => {
    if (confirm(t("chat.action.confirmDeleteAll", "确定要清空所有对话历史吗？此操作不可恢复。"))) {
      try {
        await Promise.all(conversations.map((c) => deleteConversation(c.conversation_id)));
        navigate("/home");
        toast.success(t("chat.action.clearSuccess", "已清空所有对话"));
      } catch (error) {
        toast.error(t("common.failed", "操作失败"));
      }
    }
  };

  return (
    <Sheet>
      <SheetTrigger asChild>{children}</SheetTrigger>

      <SheetContent side="left" className="w-[300px]">
        <SheetHeader>
          <div className="flex items-center justify-between pr-8">
            <SheetTitle>{t("chat.conversationList.title")}</SheetTitle>
            {conversations.length > 0 && (
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 text-muted-foreground hover:bg-destructive/10 hover:text-destructive transition-colors"
                onClick={handleClearAll}
                title={t("chat.action.clearAll", "清空全部")}
              >
                <Trash2 className="size-4" />
              </Button>
            )}
          </div>
          <SheetDescription />
        </SheetHeader>

        <SidebarMenu className="scroll-container gap-[5px] px-4">
          {isLoading ? (
            <div className="px-2 py-4 text-center text-muted-foreground text-sm">
              {t("chat.conversationList.loading")}
            </div>
          ) : conversations.length === 0 ? (
            <div className="px-2 py-4 text-center text-muted-foreground text-sm">
              {t("chat.conversationList.empty")}
            </div>
          ) : (
            conversations.map((conversation) => {
              const isActive =
                conversation.conversation_id === currentConversationId;
              return (
                <SidebarMenuItem key={conversation.conversation_id}>
                  <SidebarMenuButton
                    asChild
                    isActive={isActive}
                    className="h-auto flex-col items-start gap-1 p-2"
                  >
                    <NavLink
                      to={`/agent/${conversation.agent_name}?id=${conversation.conversation_id}`}
                    >
                      <div className="flex w-full items-center gap-1">
                        <div className="size-5 shrink-0 overflow-hidden rounded-full">
                          <AgentAvatar agentName={conversation.agent_name} />
                        </div>
                        <span className="truncate font-normal text-sm leading-5">
                          {conversation.title}
                        </span>
                      </div>
                      <span className="w-full font-normal text-muted-foreground text-xs leading-[18px]">
                        {TimeUtils.formatUTC(
                          conversation.update_time,
                          TIME_FORMATS.DATE,
                        )}
                      </span>
                    </NavLink>
                  </SidebarMenuButton>

                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <SidebarMenuAction showOnHover>
                        <MoreVertical />
                      </SidebarMenuAction>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent side="right" align="start">
                      <DropdownMenuItem
                        variant="destructive"
                        onClick={async (e) => {
                          e.stopPropagation();
                          await deleteConversation(
                            conversation.conversation_id,
                          );

                          if (
                            conversation.conversation_id ===
                            currentConversationId
                          ) {
                            navigate("/home");
                          }
                        }}
                      >
                        <Trash2 />
                        {t("chat.action.delete")}
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </SidebarMenuItem>
              );
            })
          )}
        </SidebarMenu>
      </SheetContent>
    </Sheet>
  );
};

export default AppConversationSheet;
