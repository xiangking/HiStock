import { create } from "zustand";
import { devtools, persist } from "zustand/middleware";
import { useShallow } from "zustand/shallow";
import {
  GREEN_BADGE,
  GREEN_COLOR,
  GREEN_GRADIENT,
  NEUTRAL_BADGE,
  NEUTRAL_COLOR,
  NEUTRAL_GRADIENT,
  RED_BADGE,
  RED_COLOR,
  RED_GRADIENT,
} from "@/constants/stock";
import i18n from "@/i18n";
import type { StockChangeType } from "@/types/stock";

export type StockColorMode = "GREEN_UP_RED_DOWN" | "RED_UP_GREEN_DOWN";
export type LanguageCode = "en" | "zh_CN" | "zh_TW" | "ja";
export const DEFAULT_LANGUAGE = "zh_CN";

interface AgentConfig {
  model: string;
  provider: string;
  temperature: string;
  maxTokens: string;
  searchModel?: string;
  searchProvider?: string;
  enableEmbedding?: boolean;
  embeddingModel?: string;
  embeddingProvider?: string;
  embeddingDimension?: string;
}

interface SettingsStoreState {
  stockColorMode: StockColorMode;
  language: LanguageCode;
  agentConfigs: Record<string, AgentConfig>;
  setStockColorMode: (mode: StockColorMode) => void;
  setLanguage: (language: LanguageCode) => void;
  setAgentConfig: (agentName: string, config: AgentConfig) => void;
}

const getLanguage = () => {
  if (typeof navigator === "undefined") {
    return DEFAULT_LANGUAGE;
  }
  const map: Record<string, string> = {
    "zh-Hans": "zh_CN",
    "zh-Hant": "zh_TW",
    "ja-JP": "ja",
  };
  return map[navigator.language] ?? DEFAULT_LANGUAGE;
};

const INITIAL_STATE = {
  stockColorMode: "GREEN_UP_RED_DOWN" as StockColorMode,
  language: getLanguage() as LanguageCode,
  agentConfigs: {} as Record<string, AgentConfig>,
};

/**
 * Global settings store with localStorage persistence
 */
export const useSettingsStore = create<SettingsStoreState>()(
  devtools(
    persist(
      (set) => ({
        ...INITIAL_STATE,
        setStockColorMode: (stockColorMode) => set({ stockColorMode }),
        setLanguage: (language) => {
          set({ language });
          i18n.changeLanguage(language);
        },
        setAgentConfig: (agentName, config) =>
          set((state) => ({
            agentConfigs: {
              ...state.agentConfigs,
              [agentName]: config,
            },
          })),
      }),
      {
        name: "histock-settings",
      },
    ),
    { name: "SettingsStore", enabled: import.meta.env.DEV },
  ),
);

export const useStockColorMode = () =>
  useSettingsStore(useShallow((s) => s.stockColorMode));

export const useLanguage = () =>
  useSettingsStore(useShallow((s) => s.language));

export const useAgentConfig = (agentName: string) =>
  useSettingsStore(useShallow((s) => s.agentConfigs[agentName]));

export const useSettingsActions = () =>
  useSettingsStore(
    useShallow((s) => ({
      setStockColorMode: s.setStockColorMode,
      setLanguage: s.setLanguage,
      setAgentConfig: s.setAgentConfig,
    })),
  );

/**
 * Get stock colors based on current color mode setting
 */
export const useStockColors = (): Record<StockChangeType, string> => {
  const colorMode = useStockColorMode();
  if (colorMode === "RED_UP_GREEN_DOWN") {
    return {
      positive: RED_COLOR,
      negative: GREEN_COLOR,
      neutral: NEUTRAL_COLOR,
    };
  }
  return {
    positive: GREEN_COLOR,
    negative: RED_COLOR,
    neutral: NEUTRAL_COLOR,
  };
};

/**
 * Get stock gradient colors based on current color mode setting
 */
export const useStockGradientColors = (): Record<
  StockChangeType,
  [string, string]
> => {
  const colorMode = useStockColorMode();
  if (colorMode === "RED_UP_GREEN_DOWN") {
    return {
      positive: RED_GRADIENT,
      negative: GREEN_GRADIENT,
      neutral: NEUTRAL_GRADIENT,
    };
  }
  return {
    positive: GREEN_GRADIENT,
    negative: RED_GRADIENT,
    neutral: NEUTRAL_GRADIENT,
  };
};

/**
 * Get stock badge colors based on current color mode setting
 */
export const useStockBadgeColors = (): Record<
  StockChangeType,
  { bg: string; text: string }
> => {
  const colorMode = useStockColorMode();
  if (colorMode === "RED_UP_GREEN_DOWN") {
    return {
      positive: RED_BADGE,
      negative: GREEN_BADGE,
      neutral: NEUTRAL_BADGE,
    };
  }
  return {
    positive: GREEN_BADGE,
    negative: RED_BADGE,
    neutral: NEUTRAL_BADGE,
  };
};
