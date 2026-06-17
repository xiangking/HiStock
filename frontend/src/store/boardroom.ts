import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { DebateMessage, DebateSummary } from '@/types/boardroom';
import { FactorDef } from '@/api/factor';
import { startDebateStream } from '@/api/boardroom';
import { toast } from 'sonner';

// External controller reference to keep it out of state
let abortController: (() => void) | null = null;

interface BoardroomState {
    // State
    stockCode: string;
    messages: DebateMessage[];
    isDebating: boolean;
    currentSpeakerId: string | undefined;
    summary: DebateSummary | null;
    selectedMasterIds: string[];
    topicMode: "preset" | "custom";
    selectedTopic: string;
    customTopic: string;
    selectedFactors: FactorDef[];

    // Actions
    setStockCode: (code: string) => void;
    setSelectedMasterIds: (ids: string[]) => void;
    setTopicMode: (mode: "preset" | "custom") => void;
    setSelectedTopic: (topic: string) => void;
    setCustomTopic: (topic: string) => void;
    setSelectedFactors: (factors: FactorDef[] | ((prev: FactorDef[]) => FactorDef[])) => void;

    // Core Logic
    startDebate: () => void;
    stopDebate: () => void;
    clearDebate: () => void;
}

export const useBoardroomStore = create<BoardroomState>()(
    persist(
        (set, get) => ({
            stockCode: "600519",
            messages: [],
            isDebating: false,
            currentSpeakerId: undefined,
            summary: null,
            selectedMasterIds: [],
            topicMode: "preset",
            selectedTopic: "当前估值太贵了吗？",
            customTopic: "",
            selectedFactors: [],

            setStockCode: (stockCode) => set({ stockCode }),
            setSelectedMasterIds: (selectedMasterIds) => set({ selectedMasterIds }),
            setTopicMode: (topicMode) => set({ topicMode }),
            setSelectedTopic: (selectedTopic) => set({ selectedTopic }),
            setCustomTopic: (customTopic) => set({ customTopic }),
            setSelectedFactors: (update) => set((state) => ({
                selectedFactors: typeof update === 'function' ? update(state.selectedFactors) : update
            })),

            startDebate: () => {
                const state = get();

                if (!state.stockCode) {
                    toast.error("请输入股票代码");
                    return;
                }
                if (state.selectedMasterIds.length < 2) {
                    toast.error("请至少选择两位大师参与辩论");
                    return;
                }

                // Clean up previous run if any
                if (abortController) {
                    abortController();
                    abortController = null;
                }

                set({
                    messages: [],
                    summary: null,
                    isDebating: true,
                    currentSpeakerId: undefined,
                });

                const stopStream = startDebateStream(
                    {
                        stock_code: state.stockCode,
                        master_ids: state.selectedMasterIds,
                        rounds: 2,
                        topic: state.topicMode === "preset" ? state.selectedTopic : state.customTopic,
                        factors: state.selectedFactors.map(f => f.name),
                    },
                    (msg) => {
                        // onMessage: Received a COMPLETE message (or a non-streaming message like Host)
                        set((prev) => {
                            const messages = [...prev.messages];
                            const lastMsg = messages[messages.length - 1];

                            // If the last message belongs to the same agent, replace it with the final version
                            // This handles the transition from "streaming state" to "final state"
                            if (lastMsg && lastMsg.agent_id === msg.agent_id) {
                                messages[messages.length - 1] = msg;
                                return {
                                    messages,
                                    currentSpeakerId: msg.agent_id !== 'host' ? msg.agent_id : undefined
                                };
                            }

                            // Otherwise append as new (e.g. Host messages)
                            return {
                                messages: [...messages, msg],
                                currentSpeakerId: msg.agent_id !== 'host' ? msg.agent_id : undefined
                            };
                        });
                    },
                    (err) => {
                        toast.error(`辩论出错: ${err}`);
                        set({ isDebating: false, currentSpeakerId: undefined });
                    },
                    () => {
                        set({ isDebating: false, currentSpeakerId: undefined });
                        toast.success("辩论已结束");
                    },
                    (agentId, agentName, contentDelta) => {
                        // onChunk: Received a partial content delta
                        set((prev) => {
                            const messages = [...prev.messages];
                            const lastMsg = messages[messages.length - 1];

                            if (lastMsg && lastMsg.agent_id === agentId) {
                                // Append delta to existing message
                                const updatedMsg = { ...lastMsg, content: lastMsg.content + contentDelta };
                                messages[messages.length - 1] = updatedMsg;
                                return { messages, currentSpeakerId: agentId };
                            } else {
                                // Start new message for this agent
                                const newMsg: DebateMessage = {
                                    agent_id: agentId,
                                    agent_name: agentName,
                                    content: contentDelta,
                                    round_number: prev.messages.length > 0 ? prev.messages[prev.messages.length - 1].round_number : 1, // Visual guess, corrected by final msg
                                    timestamp: new Date().toISOString(),
                                };
                                return {
                                    messages: [...messages, newMsg],
                                    currentSpeakerId: agentId
                                };
                            }
                        });
                    }
                );

                abortController = stopStream;
            },

            stopDebate: () => {
                if (abortController) {
                    abortController();
                    abortController = null;
                }
                set({ isDebating: false, currentSpeakerId: undefined });
            },

            clearDebate: () => {
                if (abortController) {
                    abortController();
                    abortController = null;
                }
                set({
                    messages: [],
                    summary: null,
                    isDebating: false,
                    currentSpeakerId: undefined,
                });
            }
        }),
        {
            name: 'boardroom_debate_storage', // local storage key
            partialize: (state) => ({
                // Persist everything except function references, though Zustand handles simple values fine
                stockCode: state.stockCode,
                messages: state.messages,
                // Don't persist isDebating as 'true' across page reloads (browser refresh), 
                // but for SPA navigation it's in memory. 
                // Actually, if we persist 'isDebating: true' to LS, on refresh the stream is gone but UI thinks it's debating.
                // So we should exclude isDebating from LS persistence? 
                // Wait, user requirement is "continue running in background" (SPA navigation).
                // Zustand in-memory state handles SPA navigation perfectly.
                // LS persistence handles "restore history" after verify reopen.
                // We should persist messages, stockCode, etc.
                // But `isDebating` should explicitly NOT be persisted as true if the stream can't be restored.
                // However, Zustand persist saves to LS on every change.
                // If we navigate, Zustand state is still in memory.
                selectedMasterIds: state.selectedMasterIds,
                topicMode: state.topicMode,
                selectedTopic: state.selectedTopic,
                customTopic: state.customTopic,
                selectedFactors: state.selectedFactors,
            }),
        }
    )
);
