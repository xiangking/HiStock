// API Query keys constants

export const queryKeyFn =
  (defaultKey: string[]) => (queryKey: (string | number)[]) => [
    ...defaultKey,
    ...queryKey,
  ];

const STOCK_QUERY_KEYS = {
  watchlist: ["watch"],
  stockList: ["stock"],
  stockDetail: queryKeyFn(["stock", "detail"]),
  stockSearch: queryKeyFn(["stock", "search"]),
  stockPrice: queryKeyFn(["stock", "price"]),
  stockHistory: queryKeyFn(["stock", "history"]),
} as const;

const AGENT_QUERY_KEYS = {
  agentList: queryKeyFn(["agent", "list"]),
  agentInfo: queryKeyFn(["agent", "info"]),
} as const;

export const CONVERSATION_QUERY_KEYS = {
  conversationList: ["conversation"],
  conversationHistory: queryKeyFn(["conversation", "history"]),
  conversationTaskList: queryKeyFn(["conversation", "task"]),
  allConversationTaskList: ["all", "conversation", "task"],
} as const;

export const SETTING_QUERY_KEYS = {
  memoryList: ["memory"],
  modelProviders: ["model", "providers"],
  modelProviderDetail: queryKeyFn(["model", "detail"]),
  dataSources: ["data", "sources"],
  storage: ["settings", "storage"],
} as const;

const STRATEGY_QUERY_KEYS = {
  strategyList: ["strategy", "list"],
  strategyApiKey: ["strategy", "api-key"],
  strategyTrades: queryKeyFn(["strategy", "trades"]),
  strategyHoldings: queryKeyFn(["strategy", "holdings"]),
  strategyPriceCurve: queryKeyFn(["strategy", "price-curve"]),
  strategyPrompts: ["strategy", "prompts"],
  strategyPortfolioSummary: queryKeyFn(["strategy", "portfolio-summary"]),
  strategyPerformance: queryKeyFn(["strategy", "performance"]),
} as const;

const BOARDROOM_QUERY_KEYS = {
  masterList: ["boardroom", "masters"],
} as const;

export const API_QUERY_KEYS = {
  STOCK: STOCK_QUERY_KEYS,
  AGENT: AGENT_QUERY_KEYS,
  CONVERSATION: CONVERSATION_QUERY_KEYS,
  SETTING: SETTING_QUERY_KEYS,
  STRATEGY: STRATEGY_QUERY_KEYS,
  BOARDROOM: BOARDROOM_QUERY_KEYS,
} as const;

/**
 * Temporary language setting
 * @description This is a temporary language setting for the API.
 */
export const USER_LANGUAGE = "en-US";

const trimTrailingSlash = (url: string) => url.replace(/\/+$/, "");

export const HISTOCK_BACKEND_URL = trimTrailingSlash(
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:18080/api/v1",
);
