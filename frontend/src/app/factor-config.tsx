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

// Models suitable for Quantitative Analysis
const AVAILABLE_MODELS = [
    { id: "openai/gpt-4o", name: "GPT-4o", provider: "openai" },
    { id: "deepseek-chat", name: "DeepSeek Chat", provider: "deepseek" },
    { id: "google/gemini-2.5-flash", name: "Gemini 2.5 Flash", provider: "google" },
    // OpenRouter alternatives
    { id: "openai/gpt-4o", name: "GPT-4o (OpenRouter)", provider: "openrouter" },
    { id: "deepseek-chat", name: "DeepSeek Chat (OpenRouter)", provider: "openrouter" },
];

export default function FactorAgentConfig() {
    const { t } = useTranslation();
    const agentName = "FactorAgent";
    const agentConfig = useAgentConfig(agentName);
    const { setAgentConfig } = useSettingsActions();

    // Model settings
    const initialModel = agentConfig?.model && AVAILABLE_MODELS.find(m => m.id === agentConfig.model)
        ? agentConfig.model
        : "openai/gpt-4o";
    const [model, setModel] = useState(initialModel);
    const [temperature, setTemperature] = useState(agentConfig?.temperature ?? "0.0"); // Precise for math
    const [maxTokens, setMaxTokens] = useState(agentConfig?.maxTokens ?? "4096");

    const allProviders = Array.from(new Set(AVAILABLE_MODELS.map(m => m.provider)));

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
            <Link to="/agent/FactorAgent" className="flex items-center gap-2 text-muted-foreground hover:text-foreground transition-colors w-fit">
                <ArrowLeft size={16} />
                <span>{t("common.back")}</span>
            </Link>

            <div className="flex items-center gap-4 mb-4">
                <AgentAvatar agentName="FactorAgent" className="size-16" />
                <div>
                    <h1 className="font-semibold text-2xl text-foreground">
                        {t("agent.config.factor_title", "Factor Analysis Settings")}
                    </h1>
                    <p className="text-muted-foreground text-sm">
                        {t("agent.config.factor_desc", "Configure the specialized quantitative analysis engine")}
                    </p>
                </div>
            </div>

            <div className="rounded-md bg-blue-500/10 border border-blue-500/20 p-4 text-sm flex items-start gap-2 text-blue-600 dark:text-blue-400 max-w-2xl">
                <Info size={16} className="mt-0.5 shrink-0" />
                <div className="flex-1">
                    <p>
                        {t("agent.config.factorNote", "Precision is key. Low temperature (0.0) is recommended for formula evaluation.")}
                    </p>
                    <Link to="/setting" className="font-medium underline hover:text-blue-500 flex items-center gap-1 mt-1">
                        <Settings size={12} />
                        {t("agent.config.manageProviders")}
                    </Link>
                </div>
            </div>

            <div className="rounded-lg border border-border bg-card p-6 space-y-6 max-w-2xl">
                <h2 className="font-medium text-lg">{t("agent.config.factorModel", "Analysis Model")}</h2>

                <div className="space-y-2">
                    <Label htmlFor="model">{t("agent.config.model")}</Label>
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
                                    >
                                        <div className="flex items-center gap-2">
                                            <span>{m.name}</span>
                                            <span className="text-xs text-muted-foreground">({m.provider})</span>
                                            {!isConfigured && <span className="text-xs text-red-400 italic">({t("common.noKey")})</span>}
                                        </div>
                                    </SelectItem>
                                );
                            })}
                        </SelectContent>
                    </Select>
                </div>

                <div className="space-y-2">
                    <Label htmlFor="temperature">{t("agent.config.temperature")}</Label>
                    <Input id="temperature" type="number" min="0" max="1" step="0.1" value={temperature} onChange={(e) => setTemperature(e.target.value)} className="w-32" />
                </div>

                <div className="space-y-2">
                    <Label htmlFor="maxTokens">{t("agent.config.maxTokens")}</Label>
                    <Input id="maxTokens" type="number" min="1024" max="32768" value={maxTokens} onChange={(e) => setMaxTokens(e.target.value)} className="w-32" />
                </div>
            </div>

            <Button onClick={handleSave} className="w-full max-w-2xl">
                <Save size={16} className="mr-2" />
                {t("agent.config.save", "Save Configuration")}
            </Button>
        </div>
    );
}
