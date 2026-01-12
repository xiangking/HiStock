import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { ArrowLeft, Save, Info, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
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

// High-reasoning models suitable for Planning & Orchestration
// High-reasoning models suitable for Planning & Orchestration
const AVAILABLE_MODELS = [
    { id: "openai/gpt-4o", name: "GPT-4o", provider: "openai" },
    { id: "openai/gpt-4o-mini", name: "GPT-4o Mini", provider: "openai" },
    { id: "deepseek-chat", name: "DeepSeek Chat", provider: "deepseek" },
    { id: "google/gemini-2.5-pro", name: "Gemini 2.5 Pro", provider: "google" },
    { id: "google/gemini-2.5-flash", name: "Gemini 2.5 Flash", provider: "google" },
    // OpenRouter alternatives
    { id: "openai/gpt-4o", name: "GPT-4o (OpenRouter)", provider: "openrouter" },
    { id: "google/gemini-2.5-pro", name: "Gemini 2.5 Pro (OpenRouter)", provider: "openrouter" },
];


export default function HiStockConfig() {
    const { t } = useTranslation();
    const agentName = "HiStockAgent";
    const agentConfig = useAgentConfig(agentName);
    const { setAgentConfig } = useSettingsActions();

    // Model settings
    const initialModel = agentConfig?.model && AVAILABLE_MODELS.find(m => m.id === agentConfig.model)
        ? agentConfig.model
        : "openai/gpt-4o";
    const [model, setModel] = useState(initialModel);
    const [temperature, setTemperature] = useState(agentConfig?.temperature ?? "0.1"); // Default low for planning
    const [maxTokens, setMaxTokens] = useState(agentConfig?.maxTokens ?? "4096");

    // Get unique providers to check
    const allProviders = Array.from(new Set(AVAILABLE_MODELS.map(m => m.provider)));

    // Check which providers have API keys
    const providerQueries = useQueries({
        queries: allProviders.map((provider) => ({
            queryKey: API_QUERY_KEYS.SETTING.modelProviderDetail([provider]),
            queryFn: () => apiClient.get<ApiResponse<ProviderDetail>>(`/models/providers/${provider}`),
            select: (data: ApiResponse<ProviderDetail>) => ({
                provider,
                hasKey: !!data.data?.api_key,
            }),
            staleTime: 60000,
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

        setAgentConfig(agentName, {
            model,
            provider: selectedModel?.provider || "openai",
            temperature,
            maxTokens
        });

        toast.success(t("agent.config.saved", "Configuration saved!"));
    };

    return (
        <div className="scroll-container flex flex-1 flex-col gap-6 p-8">
            {/* Back button */}
            <Link
                to="/agent/HiStockAgent"
                className="flex items-center gap-2 text-muted-foreground hover:text-foreground transition-colors w-fit"
            >
                <ArrowLeft size={16} />
                <span>{t("common.back", "Back")}</span>
            </Link>

            {/* Header */}
            <div className="flex items-center gap-4 mb-4">
                <AgentAvatar agentName="HiStockAgent" className="size-16" />
                <div>
                    <h1 className="font-semibold text-2xl text-foreground">
                        {t("agent.config.histock_title", "HiStock Agent Settings")}
                    </h1>
                    <p className="text-muted-foreground text-sm">
                        {t("agent.config.histock_desc", "Configure the core orchestration brain and planning model")}
                    </p>
                </div>
            </div>

            {/* Warning for unconfigured providers */}
            <div className="rounded-md bg-blue-500/10 border border-blue-500/20 p-4 text-sm flex items-start gap-2 text-blue-600 dark:text-blue-400 max-w-2xl">
                <Info size={16} className="mt-0.5 shrink-0" />
                <div className="flex-1">
                    <p>
                        {t("agent.config.plannerNote", "The Orchestrator requires a high-reasoning model for optimal task allocation.")}
                    </p>
                    <Link to="/setting" className="font-medium underline hover:text-blue-500 flex items-center gap-1 mt-1">
                        <Settings size={12} />
                        {t("agent.config.manageProviders", "Manage Providers in Settings")}
                    </Link>
                </div>
            </div>

            {/* Model Settings Card */}
            <div className="rounded-lg border border-border bg-card p-6 space-y-6 max-w-2xl">
                <h2 className="font-medium text-lg">{t("agent.config.orchestrationModel", "Orchestration Model")}</h2>

                {/* Model Selection */}
                <div className="space-y-2">
                    <div className="flex items-center gap-2">
                        <Label htmlFor="model">{t("agent.config.model", "AI Model")}</Label>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Info size={14} className="text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent className="max-w-xs">
                                {t("agent.config.plannerModelHelp", "Select a model capable of complex task decomposition.")}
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
                        <Label htmlFor="temperature">{t("agent.config.temperature", "Temperature")}</Label>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Info size={14} className="text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent className="max-w-xs">
                                {t("agent.config.plannerTemperatureHelp", "Low (0.0-0.2) recommended for stable planning.")}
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
                        <Label htmlFor="maxTokens">{t("agent.config.maxTokens", "Max Tokens")}</Label>
                        <Tooltip>
                            <TooltipTrigger asChild>
                                <Info size={14} className="text-muted-foreground cursor-help" />
                            </TooltipTrigger>
                            <TooltipContent className="max-w-xs">
                                {t("agent.config.maxTokensHelp", "Maximum length of reasoning generation.")}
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

            {/* Save button */}
            <Button onClick={handleSave} className="w-full max-w-2xl">
                <Save size={16} className="mr-2" />
                {t("agent.config.save", "Save Configuration")}
            </Button>
        </div>
    );
}
