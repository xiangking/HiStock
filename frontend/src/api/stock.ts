import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { API_QUERY_KEYS, HISTOCK_BACKEND_URL } from "@/constants/api";
import { type ApiResponse, apiClient } from "@/lib/api-client";
import { useLanguage } from "@/store/settings-store";

import type {
  Stock,
  StockDetail,
  StockHistory,
  StockInterval,
  StockPrice,
  Watchlist,
} from "@/types/stock";

const assetPath = (ticker: string) =>
  `watchlist/asset/${encodeURIComponent(ticker)}`;

export const useGetWatchlist = () =>
  useQuery({
    queryKey: API_QUERY_KEYS.STOCK.watchlist,
    queryFn: () => apiClient.get<ApiResponse<Watchlist[]>>("watchlist/"),
    select: (data) => data.data,
  });

export const useGetStocksList = (params: { query: string }) => {
  const language = useLanguage();
  const query = params.query.trim();

  return useQuery({
    queryKey: API_QUERY_KEYS.STOCK.stockSearch([query, language]),
    queryFn: ({ signal }) =>
      apiClient.get<ApiResponse<{ results: Stock[] }>>(
        `watchlist/asset/search?q=${encodeURIComponent(query)}&language=${language}&limit=20`,
        { signal },
      ),
    select: (data) => data.data.results,
    enabled: query.length >= 2,
    retry: false,
    staleTime: 10 * 60 * 1000,
  });
};

export const useAddStockToWatchlist = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (
      stock: Pick<Stock, "ticker"> & Partial<Pick<Stock, "display_name">>,
    ) =>
      apiClient.post<ApiResponse<null>>("watchlist/asset", stock),
    onSuccess: () => {
      // invalidate watchlist query cache to trigger re-fetch
      queryClient.invalidateQueries({
        queryKey: API_QUERY_KEYS.STOCK.watchlist,
      });
    },
  });
};

export const useRemoveStockFromWatchlist = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (ticker: string) =>
      apiClient.delete<ApiResponse<null>>(assetPath(ticker)),
    onSuccess: () => {
      // invalidate watchlist query cache to trigger re-fetch
      queryClient.invalidateQueries({
        queryKey: API_QUERY_KEYS.STOCK.watchlist,
      });
    },
  });
};

export const useGetStockPrice = (params: { ticker: string }) =>
  useQuery({
    queryKey: API_QUERY_KEYS.STOCK.stockPrice(Object.values(params)),
    queryFn: () =>
      apiClient.get<ApiResponse<StockPrice>>(
        `${assetPath(params.ticker)}/price`,
        { wrapError: false },
      ),
    select: (data) => data.data,
    enabled: !!params.ticker,
    retry: false,
    staleTime: 5 * 1000,
    refetchInterval: 15 * 1000,
  });

export const useGetStockHistory = (params: {
  ticker: string;
  interval: StockInterval;
  start_date: string;
  end_date: string;
}) =>
  useQuery({
    queryKey: API_QUERY_KEYS.STOCK.stockHistory(Object.values(params)),
    queryFn: () =>
      apiClient.get<
        ApiResponse<{
          prices: Array<{ timestamp: string; price: number }>;
        }>
      >(
        `${HISTOCK_BACKEND_URL}/${assetPath(params.ticker)}/price/historical?interval=${params.interval}&start_date=${encodeURIComponent(params.start_date)}&end_date=${encodeURIComponent(params.end_date)}`,
      ),
    select: (data): StockHistory[] =>
      data.data.prices.map((item) => ({
        time: item.timestamp,
        price: item.price,
      })),
    enabled: !!params.ticker,
    retry: false,
  });

export const useGetStockDetail = (params: { ticker: string }) => {
  const language = useLanguage();

  return useQuery({
    queryKey: API_QUERY_KEYS.STOCK.stockDetail([params.ticker, language]),
    queryFn: () =>
      apiClient.get<ApiResponse<StockDetail>>(
        `${assetPath(params.ticker)}?language=${language}`,
      ),
    select: (data) => data.data,
    enabled: !!params.ticker,
  });
};
