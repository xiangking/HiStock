import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { API_QUERY_KEYS } from "@/constants/api";
import { type ApiResponse, apiClient, getServerUrl } from "@/lib/api-client";
import type { MasterPersona, DebateMessage } from "@/types/boardroom";

export const useGetBoardroomMasters = () => {
    return useQuery({
        queryKey: API_QUERY_KEYS.BOARDROOM.masterList,
        queryFn: async () => {
            const response = await apiClient.get<ApiResponse<MasterPersona[]>>("/boardroom/masters");
            return response.data;
        },
    });
};

export interface CreateMasterParams {
    name: string;
    description: string;
    style?: string;
    tags?: string[];
    llm_config?: {
        provider?: string;
        model_id?: string;
        parameters?: Record<string, any>;
    };
    system_prompt?: string;
    meta_instruction?: string;
}

export interface UpdateMasterParams extends Partial<CreateMasterParams> {
    id: string;
}

export const useCreateMaster = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: async (data: CreateMasterParams) => {
            const response = await apiClient.post<ApiResponse<MasterPersona>>("/boardroom/masters", data);
            return response.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: API_QUERY_KEYS.BOARDROOM.masterList });
        },
    });
};

export const useUpdateMaster = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: async (data: UpdateMasterParams) => {
            const { id, ...rest } = data;
            const response = await apiClient.put<ApiResponse<MasterPersona>>(`/boardroom/masters/${id}`, rest);
            return response.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: API_QUERY_KEYS.BOARDROOM.masterList });
        },
    });
};

export const useDeleteMaster = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: async (id: string) => {
            await apiClient.delete<ApiResponse<void>>(`/boardroom/masters/${id}`);
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: API_QUERY_KEYS.BOARDROOM.masterList });
        },
    });
};

export interface StartDebateParams {
    stock_code: string;
    master_ids: string[];
    rounds: number;
    topic?: string;
    factors?: string[];
}

/**
 * Hook to handle streaming debate messages.
 * Note: Since this is streaming (SSE), we don't use useQuery.
 * This provides a function to start the stream and a way to handle incoming messages.
 */
export const startDebateStream = (
    params: StartDebateParams,
    onMessage: (msg: DebateMessage) => void,
    onError?: (err: any) => void,
    onComplete?: () => void,
    onChunk?: (agentId: string, agentName: string, content: string) => void,
) => {
    const url = getServerUrl("/boardroom/debate/stream");

    const eventSource = new AbortController();
    const { signal } = eventSource;

    // Track in-progress messages per agent
    const inProgressMessages: Map<string, { content: string; agentName: string; roundNumber: number }> = new Map();

    fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(params),
        signal,
    })
        .then(async (response) => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const reader = response.body?.getReader();
            if (!reader) throw new Error("ReadableStream not supported");

            const decoder = new TextDecoder();
            let buffer = "";

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split("\n");
                buffer = lines.pop() || "";

                for (const line of lines) {
                    if (line.startsWith("data: ")) {
                        try {
                            const data = JSON.parse(line.slice(6));

                            if (data.type === "error") {
                                if (onError) onError(data.error);
                                continue;
                            }

                            if (data.type === "done") {
                                // Stream completed
                                continue;
                            }

                            if (data.type === "chunk" && data.is_partial) {
                                // Partial content chunk - aggregate it
                                const key = data.agent_id;
                                const existing = inProgressMessages.get(key);
                                if (existing) {
                                    existing.content += data.content;
                                } else {
                                    inProgressMessages.set(key, {
                                        content: data.content,
                                        agentName: data.agent_name,
                                        roundNumber: data.round_number,
                                    });
                                }

                                // Optionally notify about chunk for live updates
                                if (onChunk) {
                                    onChunk(data.agent_id, data.agent_name, data.content);
                                }
                            } else if (data.type === "message_complete" && data.is_final) {
                                // Message complete - emit full message
                                const key = data.agent_id;
                                const accumulated = inProgressMessages.get(key);

                                const fullMessage: DebateMessage = {
                                    agent_id: data.agent_id,
                                    agent_name: data.agent_name || accumulated?.agentName || "",
                                    content: accumulated?.content || data.content || "",
                                    stance: data.stance,
                                    round_number: data.round_number || accumulated?.roundNumber || 0,
                                    timestamp: data.timestamp || new Date().toISOString(),
                                };

                                onMessage(fullMessage);
                                inProgressMessages.delete(key);
                            } else {
                                // Fallback: treat as legacy complete message format
                                onMessage(data as DebateMessage);
                            }
                        } catch (e) {
                            console.error("Failed to parse SSE message:", e);
                        }
                    }
                }
            }

            if (onComplete) onComplete();
        })
        .catch((err) => {
            if (err.name === 'AbortError') {
                console.log('Debate stream aborted');
            } else {
                console.error("Stream error:", err);
                if (onError) onError(err);
            }
        });

    return () => eventSource.abort();
};
