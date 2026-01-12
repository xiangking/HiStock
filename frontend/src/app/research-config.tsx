import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { ArrowLeft, Save, Info, AlertTriangle, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";
import {
    Tooltip,
    TooltipContent,
    TooltipTrigger,
} from "@/components/ui/tooltip";
import { toast } from "sonner";
import AgentAvatar from "@/components/histock/icon/agent-avatar";
import { useQueries } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";
import { API_QUERY_KEYS } from "@/constants/api";
import type { ApiResponse } from "@/lib/api-client";
import type { ProviderDetail } from "@/types/setting";

import {
    useAgentConfig,
    useSettingsActions,
} from "@/store/settings-store";

// Available models for ResearchAgent
// Available models for ResearchAgent
const AVAILABLE_MODELS = [
    { id: "deepseek-chat", name: "DeepSeek Chat", provider: "deepseek" },
    { id: "google/gemini-2.5-flash", name: "Gemini 2.5 Flash", provider: "google" },
    { id: "openai/gpt-4o", name: "GPT-4o", provider: "openai" },
    // OpenRouter alternatives
    { id: "google/gemini-2.5-flash", name: "Gemini 2.5 Flash (OpenRouter)", provider: "openrouter" },
    { id: "openai/gpt-4o", name: "GPT-4o (OpenRouter)", provider: "openrouter" },
];

// Available embedding models
const EMBEDDING_MODELS = [
    { id: "Qwen/Qwen3-Embedding-4B", name: "Qwen3 Embedding 4B", provider: "siliconflow" },
    { id: "gemini-embedding-001", name: "Gemini Embedding", provider: "google" },
    { id: "openai/text-embedding-3-small", name: "OpenAI Embedding Small", provider: "openai" },
    { id: "openai/text-embedding-3-small", name: "OpenAI Embedding Small (OpenRouter)", provider: "openrouter" },
];

export default function ResearchConfig() {
    const { t } = useTranslation();
    const agentName = "ResearchAgent";
    const agentConfig = useAgentConfig(agentName);
    const { setAgentConfig } = useSettingsActions();

    // Primary model settings
    const initialModel = agentConfig?.model && AVAILABLE_MODELS.find(m => m.id === agentConfig.model)
        ? agentConfig.model
        : "deepseek-chat";
    const [model, setModel] = useState(initialModel);
    const [temperature, setTemperature] = useState(agentConfig?.temperature ?? "0.7");
    const [maxTokens, setMaxTokens] = useState(agentConfig?.maxTokens ?? "8192");

    // Embedding settings
    const [enableEmbedding, setEnableEmbedding] = useState(agentConfig?.enableEmbedding ?? false);
    const [embeddingModel, setEmbeddingModel] = useState(agentConfig?.embeddingModel ?? "Qwen/Qwen3-Embedding-4B");
    const [embeddingDimension, setEmbeddingDimension] = useState(agentConfig?.embeddingDimension ?? "2560");

    // Get unique providers to check
    const allProviders = Array.from(new Set([
        ...AVAILABLE_MODELS.map(m => m.provider),
        ...EMBEDDING_MODELS.map(m => m.provider)
    ]));

    // Check which providers have API keys
    const providerQueries = useQueries({
        queries: allProviders.map((provider) => ({
            queryKey: API_QUERY_KEYS.SETTING.modelProviderDetail([provider]),
            queryFn: () => apiClient.get<ApiResponse<ProviderDetail>>(`/models/providers/${provider}`),
            select: (data: ApiResponse<ProviderDetail>) => ({
                provider,
                hasKey: !!data.data?.api_key,
            }),
            staleTime: 60000, // 1 minute
        })),
    });

    const configuredProviders = providerQueries.reduce((acc, query) => {
        if (query.data) {
            acc[query.data.provider] = query.data.hasKey;
        }
        return acc;
    }, {} as Record<string, boolean>);

    const isLoadingProviders = providerQueries.some(q => q.isLoading);

    const handleSave = () => {
        const selectedModel = AVAILABLE_MODELS.find(m => m.id === model);
        const selectedEmbedding = EMBEDDING_MODELS.find(m => m.id === embeddingModel);

        setAgentConfig(agentName, {
            model,
            provider: selectedModel?.provider || "deepseek",
            temperature,
            maxTokens,
            enableEmbedding,
            embeddingModel: enableEmbedding ? embeddingModel : undefined,
            embeddingProvider: enableEmbedding ? (selectedEmbedding?.provider || "siliconflow") : undefined,
            embeddingDimension: enableEmbedding ? embeddingDimension : undefined,
        });

        toast.success(t("research.config.saved", "Configuration saved!"));
    };

    return (
        <div className="scroll-container flex flex-1 flex-col gap-6 p-8">
            {/* Back button */}
            <Link
                to="/agent/ResearchAgent"
                className="flex items-center gap-2 text-muted-foreground hover:text-foreground transition-colors w-fit"
            >
                <ArrowLeft size={16} />
                <span>{t("common.back", "Back")}</span>
            </Link>

            {/* Header */}
            <div className="flex items-center gap-4 mb-4">
                <AgentAvatar agentName="ResearchAgent" className="size-16" />
                <div>
                    <h1 className="font-semibold text-2xl text-foreground">
                        {t("research.config.title", "Research Agent Settings")}
                    </h1>
                    <p className="text-muted-foreground text-sm">
                        {t("research.config.description", "Configure the AI model and behavior")}
                    </p>
                </div>
            </div>

            {/* Global Warning for unconfigured providers */}
            <div className="rounded-md bg-blue-500/10 border border-blue-500/20 p-4 text-sm flex items-start gap-2 text-blue-600 dark:text-blue-400 max-w-2xl">
                <Info size={16} className="mt-0.5 shrink-0" />
                <div className="flex-1">
                    <p>
                        {t("research.config.providerNote", "Ensure the selected model's provider is configured with an API Key.")}
                    </p>
                    <Link to="/setting" className="font-medium underline hover:text-blue-500 flex items-center gap-1 mt-1">
                        <Settings size={12} />
                        {t("research.config.manageProviders", "Manage Providers in Settings")}
                    </Link>
                </div>
            </div>

            {/* Primary Model Settings Card */}
            <div className="rounded-lg border border-border bg-card p-6 space-y-6 max-w-2xl">
                <h2 className="font-medium text-lg">{t("research.config.primaryModel", "Primary Model")}</h2>

                {/* Model Selection */}
                <div className="space-y-2">
                    <div className="flex items-center gap-2">
                        <Label htmlFor="model">{t("research.config.model", "AI Model")}</Label>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Info size={14} className="text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent className="max-w-xs">
                                {t("research.config.modelHelp", "Select the AI model for analysis. Different models have different capabilities and costs.")}
                            </TooltipContent>
                        </Tooltip>
                    </div>
                    <Select value={model} onValueChange={setModel}>
                        <SelectTrigger className="w-full">
                            <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                            {AVAILABLE_MODELS.map((m) => {
                                const isConfigured = isLoadingProviders || configuredProviders[m.provider];
                                return (
                                    <SelectItem
                                        key={`${m.provider}-${m.id}`}
                                        value={m.id}
                                        disabled={!isConfigured}
                                        className={!isConfigured ? "text-muted-foreground" : ""}
                                    >
                                        <div className="flex items-center gap-2">
                                            <span>{m.name}</span>
                                            <span className="text-xs text-muted-foreground">({m.provider})</span>
                                            {!isConfigured && <span className="text-xs text-red-400 italic">({t("common.noKey", "No Key")})</span>}
                                        </div>
                                    </SelectItem>
                                );
                            })}
                        </SelectContent>
                    </Select>
                </div>

                {/* Temperature */}
                <div className="space-y-2">
                    <div className="flex items-center gap-2">
                        <Label htmlFor="temperature">{t("research.config.temperature", "Temperature")}</Label>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Info size={14} className="text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent className="max-w-xs">
                                {t("research.config.temperatureHelp", "0.0 = deterministic, 1.0 = creative. Recommended: 0.3-0.7 for research.")}
                            </TooltipContent>
                        </Tooltip>
                    </div>
                    <Input
                        id="temperature"
                        type="number"
                        min="0"
                        max="1"
                        step="0.1"
                        value={temperature}
                        onChange={(e) => setTemperature(e.target.value)}
                        className="w-32"
                    />
                </div>

                {/* Max Tokens */}
                <div className="space-y-2">
                    <div className="flex items-center gap-2">
                        <Label htmlFor="maxTokens">{t("research.config.maxTokens", "Max Tokens")}</Label>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Info size={14} className="text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent className="max-w-xs">
                                {t("research.config.maxTokensHelp", "Maximum length of generated response.")}
                            </TooltipContent>
                        </Tooltip>
                    </div>
                    <Input
                        id="maxTokens"
                        type="number"
                        min="1024"
                        max="32768"
                        step="1024"
                        value={maxTokens}
                        onChange={(e) => setMaxTokens(e.target.value)}
                        className="w-32"
                    />
                </div>
            </div>

            {/* Embedding Settings Card */}
            <div className="rounded-lg border border-border bg-card p-6 space-y-6 max-w-2xl">
                <div className="flex items-center justify-between">
                    <div>
                        <h2 className="font-medium text-lg">{t("research.config.embedding", "Knowledge Base (Embedding)")}</h2>
                        <p className="text-sm text-muted-foreground">
                            {t("research.config.embeddingDesc", "Enable document search and RAG capabilities")}
                        </p>
                    </div>
                    <Switch checked={enableEmbedding} onCheckedChange={setEnableEmbedding} />
                </div>

                {/* Warning when disabled */}
                {!enableEmbedding && (
                    <div className="rounded-md bg-amber-500/10 border border-amber-500/20 p-4 text-sm">
                        <p className="flex items-start gap-2 text-amber-600 dark:text-amber-400">
                            <AlertTriangle size={16} className="mt-0.5 shrink-0" />
                            <span>
                                {t("research.config.embeddingDisabledWarning",
                                    "Without embedding, the following features will be unavailable: document search, SEC filing analysis, knowledge base queries. The agent can still perform web search and basic analysis."
                                )}
                            </span>
                        </p>
                    </div>
                )}

                {/* Embedding settings (only shown when enabled) */}
                {enableEmbedding && (
                    <>
                        {/* Embedding Model Selection */}
                        <div className="space-y-2">
                            <div className="flex items-center gap-2">
                                <Label>{t("research.config.embeddingModel", "Embedding Model")}</Label>
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Info size={14} className="text-muted-foreground cursor-help" />
                                    </TooltipTrigger>
                                    <TooltipContent className="max-w-xs">
                                        {t("research.config.embeddingModelHelp", "Model used to convert documents into vectors for search.")}
                                    </TooltipContent>
                                </Tooltip>
                            </div>
                            <Select value={embeddingModel} onValueChange={setEmbeddingModel}>
                                <SelectTrigger className="w-full">
                                    <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                    {EMBEDDING_MODELS.map((m) => {
                                        const isConfigured = isLoadingProviders || configuredProviders[m.provider];
                                        return (
                                            <SelectItem
                                                key={`${m.provider}-${m.id}`}
                                                value={m.id}
                                                disabled={!isConfigured}
                                                className={!isConfigured ? "text-muted-foreground" : ""}
                                            >
                                                <div className="flex items-center gap-2">
                                                    <span>{m.name}</span>
                                                    <span className="text-xs text-muted-foreground">({m.provider})</span>
                                                    {!isConfigured && <span className="text-xs text-red-400 italic">({t("common.noKey", "No Key")})</span>}
                                                </div>
                                            </SelectItem>
                                        );
                                    })}
                                </SelectContent>
                            </Select>
                        </div>

                        {/* Embedding Dimension */}
                        <div className="space-y-2">
                            <div className="flex items-center gap-2">
                                <Label htmlFor="embeddingDimension">{t("research.config.embeddingDimension", "Vector Dimension")}</Label>
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Info size={14} className="text-muted-foreground cursor-help" />
                                    </TooltipTrigger>
                                    <TooltipContent className="max-w-xs">
                                        {t("research.config.embeddingDimensionHelp", "Dimension of embedding vectors. Higher = more precision but more memory. Common: 1536, 2560, 3072.")}
                                    </TooltipContent>
                                </Tooltip>
                            </div>
                            <Input
                                id="embeddingDimension"
                                type="number"
                                min="256"
                                max="4096"
                                step="256"
                                value={embeddingDimension}
                                onChange={(e) => setEmbeddingDimension(e.target.value)}
                                className="w-32"
                            />
                        </div>
                    </>
                )}
            </div>

            {/* Save button */}
            <Button onClick={handleSave} className="w-full max-w-2xl">
                <Save size={16} className="mr-2" />
                {t("research.config.save", "Save Configuration")}
            </Button>
        </div>
    );
}

