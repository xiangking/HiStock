import { useQueryClient } from "@tanstack/react-query";
import { type FC, memo, useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Navigate,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router";
import { toast } from "sonner";
import { useGetAgentInfo } from "@/api/agent";
import { useGetConversationHistory, usePollTaskList } from "@/api/conversation";
import { API_QUERY_KEYS } from "@/constants/api";
import useSSE from "@/hooks/use-sse";
import { getServerUrl } from "@/lib/api-client";
import { tracker } from "@/lib/tracker";
import {
  MultiSectionProvider,
  useMultiSection,
} from "@/provider/multi-section-provider";
import {
  useAgentStoreActions,
  useCurrentConversation,
} from "@/store/agent-store";
import { useAgentConfig } from "@/store/settings-store";
import type {
  AgentStreamRequest,
  AgentViewProps,
  MultiSectionComponentType,
  SectionComponentType,
  SSEData,
} from "@/types/agent";

// ... (existing imports)

import {
  ChatConversationHeader,
  ChatInputArea,
  ChatMultiSectionComponent,
  ChatSectionComponent,
  ChatThreadArea,
  ChatWelcomeScreen,
} from "../chat-conversation";
import { FactorSelector } from "../factor-selector";
import type { FactorDef } from "@/api/factor";

interface CommonAgentAreaProps {
  agentName: string;
  titleOverride?: string;
  hideTags?: boolean;
  hideFactors?: boolean;
  hideActions?: boolean;
  configPath?: string;
}

const CommonAgentAreaContent: FC<CommonAgentAreaProps> = ({ agentName, titleOverride, hideTags, hideFactors, hideActions, configPath }) => {
  const { t } = useTranslation();
  const agentConfig = useAgentConfig(agentName);
  const { data: agent, isLoading: isLoadingAgent } = useGetAgentInfo({
    agentName: agentName ?? "",
  });

  const conversationId = useSearchParams()[0].get("id") ?? "";
  const navigate = useNavigate();
  const location = useLocation();
  const inputValueFromLocation = location.state?.inputValue;

  const [inputValue, setInputValue] = useState<string>("");
  const [attachedFactors, setAttachedFactors] = useState<FactorDef[]>([]);

  // Load factor from navigation state
  useEffect(() => {
    const stateFactor = location.state?.attachedFactor as FactorDef | undefined;
    if (stateFactor) {
      setAttachedFactors(prev => {
        if (prev.some(f => f.id === stateFactor.id)) return prev;
        return [...prev, stateFactor];
      });
      // Note: input value is now set via inputValueFromLocation effect below
    }
  }, [location.state]);

  // Use optimized hooks with built-in shallow comparison
  const { curConversation, curConversationId } = useCurrentConversation();
  const {
    dispatchAgentStore,
    setCurConversationId,
    dispatchAgentStoreHistory,
  } = useAgentStoreActions();

  const queryClient = useQueryClient();

  const { data: conversationHistory } =
    useGetConversationHistory(conversationId);
  const { data: taskList } = usePollTaskList(conversationId);

  // Load conversation history (only once when conversation changes)
  useEffect(() => {
    if (
      !conversationId ||
      !conversationHistory ||
      conversationHistory.length === 0
    )
      return;

    dispatchAgentStoreHistory(conversationId, conversationHistory, true);
  }, [conversationId, conversationHistory, dispatchAgentStoreHistory]);

  // Update task list (polls every 30s)
  useEffect(() => {
    if (!conversationId || !taskList || taskList.length === 0) return;

    dispatchAgentStoreHistory(conversationId, taskList);
  }, [conversationId, taskList, dispatchAgentStoreHistory]);

  // Initialize SSE connection using the useSSE hook
  const { connect, close, isStreaming } = useSSE({
    url: getServerUrl("/agents/stream"),
    handlers: {
      onData: (sseData: SSEData) => {
        // Update agent store using the reducer
        dispatchAgentStore(sseData);

        // Handle specific UI state updates
        const { event, data } = sseData;
        switch (event) {
          case "conversation_started":
            navigate(`/agent/${agentName}?id=${data.conversation_id}`, {
              replace: true,
            });
            queryClient.invalidateQueries({
              queryKey: API_QUERY_KEYS.CONVERSATION.conversationList,
            });
            break;

          case "component_generator":
            if (data.payload.component_type === "subagent_conversation") {
              queryClient.invalidateQueries({
                queryKey: API_QUERY_KEYS.CONVERSATION.conversationList,
              });
            }
            break;

          case "system_failed":
            // Handle system errors in UI layer
            toast.error(data.payload.content, {
              closeButton: true,
              duration: 30 * 1000,
            });
            break;

          case "done":
            close();
            break;

          // All message-related events are handled by the store
          default:
            break;
        }
      },
      onOpen: () => {
        console.log("✅ SSE connection opened");
      },
      onError: (error: Error) => {
        console.error("❌ SSE connection error:", error);
      },
      onClose: () => {
        console.log("🔌 SSE connection closed");
      },
    },
  });

  // Send message to agent
  // biome-ignore lint/correctness/useExhaustiveDependencies: connect is no need to be in dependencies
  const sendMessage = useCallback(
    async (message: string) => {
      try {
        const finalQuery = message;
        let contextData: Record<string, unknown> | undefined;

        // Inject Factor Context if present
        // Instead of modifying the query visibly, we pass it as context_data
        if (attachedFactors.length > 0) {
          const factorContext = attachedFactors.map(f => `- ${f.name} (ID: ${f.id}): ${f.formula}`).join("\n");
          contextData = {
            quantitative_factors: factorContext
          };
        }

        const request: AgentStreamRequest = {
          query: finalQuery,
          agent_name: agentName,
          conversation_id: conversationId,
          context_data: contextData,
        };

        if (agentConfig) {
          request.llm_config = {
            provider: agentConfig.provider,
            model_id: agentConfig.model,
            parameters: {
              temperature: Number.parseFloat(agentConfig.temperature),
              max_tokens: Number.parseInt(agentConfig.maxTokens, 10),
            },
          };
        }


        tracker.send("use", {
          agent_name: agentName,
        });

        // Connect SSE client with request body to receive streaming response
        await connect(JSON.stringify(request));
      } catch (error) {
        console.error("Failed to send message:", error);
      }
    },
    [agentName, conversationId, attachedFactors],
  );

  useEffect(() => {
    if (curConversationId !== conversationId) {
      setCurConversationId(conversationId);
    }
  }, [setCurConversationId, curConversationId, conversationId]);

  useEffect(() => {
    if (inputValueFromLocation) {
      // Only pre-fill the input field, don't auto-send
      setInputValue(inputValueFromLocation);
      // Clear the state after using it once to prevent re-triggering on page refresh
      navigate(".", { replace: true, state: { attachedFactor: location.state?.attachedFactor } });
    }
  }, [inputValueFromLocation, navigate, location.state?.attachedFactor]);

  const { currentSection } = useMultiSection();

  // NOTE: attachedFactors and inputValue state are already defined above.
  // The useEffect for location state is also above.

  const handleSendMessage = useCallback(async () => {
    if (!inputValue.trim()) return;
    try {
      await sendMessage(inputValue);
      setInputValue("");
    } catch (error) {
      // Keep input value on error so user doesn't lose their text
      console.error("Failed to send message:", error);
    }
  }, [inputValue, sendMessage]);

  const handleInputChange = useCallback((value: string) => {
    setInputValue(value);
  }, []);

  if (isLoadingAgent) return null;
  if (!agent) return <Navigate to="/" replace />;

  // Check if conversation has any messages
  const hasMessages =
    curConversation?.threads && Object.keys(curConversation.threads).length > 0;

  const FactorSection = !hideFactors && (
    <div className="w-full max-w-3xl px-4 pb-2 flex items-center gap-2 flex-wrap">
      <FactorSelector
        selectedFactors={attachedFactors}
        onSelect={(f) => setAttachedFactors(prev => [...prev, f])}
        onRemove={(id) => setAttachedFactors(prev => prev.filter(f => f.id !== id))}
      />
      {attachedFactors.map(f => (
        <div key={f.id} className="text-xs bg-muted px-2 py-1 rounded-full flex items-center gap-1">
          {f.name}
          <button
            type="button"
            onClick={() => setAttachedFactors(prev => prev.filter(item => item.id !== f.id))}
            className="text-muted-foreground hover:text-foreground"
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );

  if (!hasMessages) {
    return (
      <>
        <ChatConversationHeader agent={agent} titleOverride={titleOverride} hideTags={hideTags} hideActions={hideActions} configPath={configPath} />
        <ChatWelcomeScreen
          title={t("agent.welcome", { name: agent.display_name })}
          inputValue={inputValue}
          onInputChange={handleInputChange}
          onSendMessage={handleSendMessage}
          disabled={isStreaming}
        >
          {FactorSection}
        </ChatWelcomeScreen>
      </>
    );
  }

  return (
    <div className="flex flex-1 overflow-hidden">
      {/* main section */}
      <section className="flex flex-1 flex-col items-center">
        <ChatConversationHeader agent={agent} titleOverride={titleOverride} hideTags={hideTags} hideActions={hideActions} />

        <ChatThreadArea
          threads={curConversation.threads}
          isStreaming={isStreaming}
        />

        {/* Input area now only in main section */}
        {/* Factor Selector & Tags */}
        {FactorSection}

        <ChatInputArea
          className="main-chat-area mb-8"
          value={inputValue}
          onChange={handleInputChange}
          onSend={handleSendMessage}
          placeholder={t("chat.input.placeholder")}
          disabled={isStreaming}
          variant="chat"
        />
      </section>

      {/* Chat section components: one section per special component_type */}
      {Object.entries(curConversation.sections).map(
        ([componentType, threadView]) => {
          return (
            <ChatSectionComponent
              key={componentType}
              // TODO: componentType as type assertion is not safe, find a better way to do this
              componentType={componentType as SectionComponentType}
              threadView={threadView}
            />
          );
        },
      )}

      {/* Multi-section detail view */}
      {currentSection && (
        <section className="flex flex-1 flex-col py-4">
          <div className="scroll-container">
            <ChatMultiSectionComponent
              componentType={
                // only the component_type is the same as the MultiSectionComponentType
                currentSection.component_type as MultiSectionComponentType
              }
              content={currentSection.payload.content}
            />
          </div>
        </section>
      )}
    </div>
  );
};

const CommonAgentArea: FC<CommonAgentAreaProps> = (props) => {
  return (
    <MultiSectionProvider>
      <CommonAgentAreaContent {...props} />
    </MultiSectionProvider>
  );
};

export default memo(CommonAgentArea);
