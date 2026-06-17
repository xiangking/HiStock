import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { HISTOCK_BACKEND_URL } from "@/constants/api";
import i18n from "@/i18n";
import { type ApiResponse, apiClient } from "@/lib/api-client";
import { useLanguage } from "@/store/settings-store";

export interface DefaultTicker {
  ticker: string;
  symbol: string;
  name: string;
}

export interface DefaultTickersResponse {
  region: string;
  tickers: DefaultTicker[];
}

export const useBackendHealth = () => {
  return useQuery({
    queryKey: ["backend-health"],
    queryFn: () => apiClient.get<boolean>("/healthz"),
    retry: false,
    refetchInterval: (query) => {
      return query.state.status === "error" ? 2000 : 10000;
    },
    refetchOnWindowFocus: true,
  });
};

/**
 * Get region-aware default tickers for homepage display.
 * Returns A-share indices for China mainland users,
 * global indices for other regions.
 *
 * @param region - Optional region override for testing (e.g., "cn" or "default").
 *                 In development, you can set this to test different regions.
 */
export const useGetDefaultTickers = (region?: string) => {
  const language = useLanguage();

  return useQuery({
    queryKey: ["system", "default-tickers", region, language],
    queryFn: () => {
      const regionParam = region ? `region=${region}` : "";
      const langParam = `language=${language}`;
      const params = [regionParam, langParam].filter(Boolean).join("&");

      return apiClient.get<ApiResponse<DefaultTickersResponse>>(
        `system/default-tickers?${params}`,
      );
    },
    select: (data) => data.data,
    staleTime: 1000 * 60 * 60, // Cache for 1 hour, region doesn't change frequently
  });
};

export const useFactoryReset = () => {
  return useMutation({
    mutationFn: () =>
      apiClient.post<ApiResponse<void>>(
        `${HISTOCK_BACKEND_URL}/system/factory-reset`,
      ),
    onSuccess: () => {
      // Clear all local storage
      localStorage.clear();
      // Force reload to reset all state
      window.location.reload();
    },
    onError: (error) => {
      toast.error(i18n.t("general.reset.error", "Factory reset failed"));
      console.error(error);
    },
  });
};
