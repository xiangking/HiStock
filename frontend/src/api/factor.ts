import { apiClient } from "@/lib/api-client";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";

export interface FactorDef {
    id: string;
    name: string;
    formula: string;
    description: string;
    category: string;
    is_system?: boolean;
}

export interface FactorEvaluateResult {
    success: boolean;
    value?: any;
    signal?: boolean;
    last_date?: string;
    interval?: string;
    error?: string;
}

// Variable and interval types for reference
export type FactorVariables = Record<string, string>;
export type FactorIntervals = Record<string, string>;

// Predefined indicator functions (not from API, but for UI display)
export const FACTOR_FUNCTIONS = {
    "MA(series, period)": "Simple Moving Average (移动平均)",
    "EMA(series, period)": "Exponential Moving Average (指数移动平均)",
    "RSI(series, period)": "Relative Strength Index (相对强弱指标)",
    "MACD(series, fast, slow, signal)": "MACD Indicator (MACD指标)",
    "BOLL(series, period, nbdevup, nbdevdn)": "Bollinger Bands (布林带)",
    "CROSS(series_a, series_b)": "Cross signal detection (交叉信号)",
};

// Multi-timeframe variable suffixes
export const VARIABLE_SUFFIXES = {
    "_1M": "1分钟数据",
    "_5M": "5分钟数据",
    "_15M": "15分钟数据",
    "_30M": "30分钟数据",
    "_60M": "60分钟数据",
    "_1D": "日线数据",
};

export const useGetFactors = () => {
    return useQuery({
        queryKey: ["factors"],
        queryFn: async () => {
            const res = await apiClient.get<FactorDef[]>("/factor/list");
            return res;
        }
    });
};

export const useGetFactorVariables = () => {
    return useQuery({
        queryKey: ["factor-variables"],
        queryFn: async () => {
            const res = await apiClient.get<FactorVariables>("/factor/variables");
            return res;
        },
        staleTime: Infinity, // Variables don't change often
    });
};

export const useGetFactorIntervals = () => {
    return useQuery({
        queryKey: ["factor-intervals"],
        queryFn: async () => {
            const res = await apiClient.get<FactorIntervals>("/factor/intervals");
            return res;
        },
        staleTime: Infinity, // Intervals don't change often
    });
};

export const useGetFactorReference = () => {
    const variables = useGetFactorVariables();
    const intervals = useGetFactorIntervals();

    return {
        variables: variables.data,
        intervals: intervals.data,
        functions: FACTOR_FUNCTIONS,
        isLoading: variables.isLoading || intervals.isLoading,
        isError: variables.isError || intervals.isError,
    };
};

export const useCreateFactor = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: async (data: { name: string, formula: string, description: string, category: string }) => {
            const res = await apiClient.post<FactorDef>("/factor/create", data);
            return res;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["factors"] });
        }
    });
};

export const useDeleteFactor = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: async (id: string) => {
            await apiClient.delete(`/factor/${id}`);
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["factors"] });
        }
    });
};

export const useEvaluateFactor = () => {
    return useMutation({
        mutationFn: async ({ formula, symbol, interval = "daily" }: { formula: string, symbol: string, interval?: string }) => {
            const res = await apiClient.post<FactorEvaluateResult>("/factor/evaluate", {
                formula,
                symbol,
                interval
            });
            return res;
        }
    });
};
