import { useForm } from "@tanstack/react-form";
import { useTranslation } from "react-i18next";
import { useGetModelProviders, useGetModelProviderDetail } from "@/api/setting";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { Field, FieldLabel } from "@/components/ui/field";
import { useQueries } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";
import { API_QUERY_KEYS } from "@/constants/api";
import type { ApiResponse } from "@/lib/api-client";
import type { ProviderDetail } from "@/types/setting";
import { Info, Settings, AlertTriangle } from "lucide-react";
import { Link } from "react-router";

interface ModelConfigFormProps {
    form: any;
    defaultConfig?: {
        provider?: string;
        model_id?: string;
        parameters?: Record<string, any>;
    };
}

export function ModelConfigForm({ form }: ModelConfigFormProps) {
    const { t } = useTranslation();
    const { data: providers = [], isLoading: isLoadingList } = useGetModelProviders();

    // Check availability (API Key) for all providers
    const providerQueries = useQueries({
        queries: providers.map((p) => ({
            queryKey: API_QUERY_KEYS.SETTING.modelProviderDetail([p.provider]),
            queryFn: () => apiClient.get<ApiResponse<ProviderDetail>>(`/models/providers/${p.provider}`),
            select: (data: ApiResponse<ProviderDetail>) => ({
                provider: p.provider,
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

    const isLoadingDetails = providerQueries.some(q => q.isLoading);
    const isLoading = isLoadingList || isLoadingDetails;

    return (
        <div className="flex flex-col gap-4 rounded-lg border p-4 bg-muted/30">
            <h3 className="font-semibold text-sm">LLM Configuration</h3>

            {/* Provider Selection */}
            <form.Field name="model_config.provider">
                {(field: any) => {
                    const selectedProvider = field.state.value;
                    const isSelectedConfigured = configuredProviders[selectedProvider];

                    return (
                        <Field>
                            <FieldLabel className="text-sm font-medium">Provider</FieldLabel>

                            {/* Warning if selected is somehow unconfigured (e.g. from loaded state) */}
                            {selectedProvider && !isSelectedConfigured && !isLoading && (
                                <div className="mb-2 rounded-md bg-amber-500/10 border border-amber-500/20 p-3 text-xs flex items-start gap-2 text-amber-600 dark:text-amber-400">
                                    <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                                    <div className="flex-1">
                                        <p className="font-medium">Provider Not Configured</p>
                                        <p className="mt-1">
                                            Selected provider has no API Key.
                                            <Link to="/setting" className="ml-1 underline hover:text-amber-500 inline-flex items-center gap-1">
                                                Configure <Settings size={10} />
                                            </Link>
                                        </p>
                                    </div>
                                </div>
                            )}

                            <Select
                                value={field.state.value || ""}
                                onValueChange={(val: string) => {
                                    field.handleChange(val);
                                    // Reset model_id when provider changes
                                    form.setFieldValue("model_config.model_id", "");
                                }}
                            >
                                <SelectTrigger>
                                    <SelectValue placeholder="Select Provider" />
                                </SelectTrigger>
                                <SelectContent>
                                    {providers.map((p) => {
                                        const isConfigured = isLoading || configuredProviders[p.provider];
                                        return (
                                            <SelectItem
                                                key={p.provider}
                                                value={p.provider}
                                                disabled={!isConfigured}
                                                className={!isConfigured ? "text-muted-foreground" : ""}
                                            >
                                                <div className="flex items-center gap-2">
                                                    <span>{t(`strategy.providers.${p.provider}`) || p.provider}</span>
                                                    {!isConfigured && <span className="text-xs text-red-400 italic">({t("common.noKey", "No Key")})</span>}
                                                </div>
                                            </SelectItem>
                                        );
                                    })}
                                </SelectContent>
                            </Select>
                        </Field>
                    );
                }}
            </form.Field>

            {/* Model ID Selection/Input - needs to subscribe to changes */}
            <form.Subscribe
                selector={(state: any) => state.values.model_config?.provider}
                children={(provider: string) => (
                    <ModelIdField form={form} provider={provider} />
                )}
            />

            <form.Field name="model_config.parameters.temperature">
                {(field: any) => (
                    <Field>
                        <FieldLabel className="text-sm font-medium">Temperature (Creativity)</FieldLabel>
                        <Input
                            type="number"
                            step="0.1"
                            min="0"
                            max="2"
                            placeholder="0.7"
                            value={field.state.value || ""}
                            onChange={(e) => field.handleChange(e.target.value ? parseFloat(e.target.value) : undefined)}
                        />
                    </Field>
                )}
            </form.Field>
        </div>
    );
}

function ModelIdField({ form, provider }: { form: any, provider: string }) {
    const { data: providerDetail } = useGetModelProviderDetail(provider);
    const models = providerDetail?.models || [];

    // If provider is not provided or detail loading, we can't show much, but usually provider is selected.

    return (
        <form.Field name="model_config.model_id">
            {(field: any) => (
                <Field>
                    <FieldLabel className="text-sm font-medium">Model ID</FieldLabel>
                    {models.length > 0 ? (
                        <Select
                            value={field.state.value || ""}
                            onValueChange={field.handleChange}
                        >
                            <SelectTrigger>
                                <SelectValue placeholder="Select Model" />
                            </SelectTrigger>
                            <SelectContent>
                                {models.map((m) => (
                                    <SelectItem key={m.model_id} value={m.model_id}>
                                        {m.model_name}
                                    </SelectItem>
                                ))}
                            </SelectContent>
                        </Select>
                    ) : (
                        <Input
                            placeholder="Enter Model ID"
                            value={field.state.value || ""}
                            onChange={(e) => field.handleChange(e.target.value)}
                        />
                    )}
                    <p className="text-xs text-muted-foreground mt-1">
                        Leave empty to use configured defaults.
                    </p>
                </Field>
            )}
        </form.Field>
    );
}
