import { type ApiResponse, apiClient } from "@/lib/api-client";
import { useQuery } from "@tanstack/react-query";

export interface NewsItem {
    title: string;
    summary: string;
    published_at: string;
    url: string | null;
    source: string | null;
}

export interface NewsListData {
    items: NewsItem[];
    total: number;
    fetched_at: string;
}

export type NewsSource = "eastmoney" | "caixin";

/**
 * Fetch A-share market news
 */
export const useGetMarketNews = (limit: number = 50, source: NewsSource = "eastmoney") => {
    return useQuery({
        queryKey: ["news", "market", limit, source],
        queryFn: async () => {
            const response = await apiClient.get<ApiResponse<NewsListData>>(
                `news/?limit=${limit}&source=${source}`
            );
            return response.data;
        },
        staleTime: 60 * 1000, // Cache for 1 minute
        refetchInterval: 5 * 60 * 1000, // Auto-refresh every 5 minutes
    });
};

/**
 * Fetch news for a specific stock
 */
export const useGetStockNews = (symbol: string, limit: number = 20) => {
    return useQuery({
        queryKey: ["news", "stock", symbol, limit],
        queryFn: async () => {
            const response = await apiClient.get<ApiResponse<NewsListData>>(
                `news/stock/${symbol}?limit=${limit}`
            );
            return response.data;
        },
        staleTime: 60 * 1000,
        refetchInterval: 5 * 60 * 1000,
        enabled: !!symbol,
    });
};
