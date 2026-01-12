import { useTheme } from "next-themes";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { useAllPollTaskList } from "@/api/conversation";
import {
  IconGroupDarkPng,
  IconGroupPng,
  MessageGroupDarkPng,
  MessageGroupPng,
  TrendDarkPng,
  TrendPng,
} from "@/assets/png";
import { AutoTrade, Boardroom, NewsPush, ResearchReport, Market } from "@/assets/svg";
import TradingViewTickerTape from "@/components/tradingview/tradingview-ticker-tape";
import SvgIcon from "@/components/histock/icon/svg-icon";
import ChatInputArea from "../agent/components/chat-conversation/chat-input-area";
import { AgentSuggestionsList, AgentTaskCards } from "./components";

const INDEX_SYMBOLS = [
  "SSE:000001",   // 上证指数
  "SZSE:399001",  // 深证成指
  "SZSE:399006",  // 创业板指
  "SSE:000300",   // 沪深300
  "SSE:000688",   // 科创50
  "INDEX:HSI",    // 恒生指数
  "NASDAQ:IXIC",  // 纳斯达克
];

function Home() {
  const { t, i18n } = useTranslation();
  const { resolvedTheme } = useTheme();
  const navigate = useNavigate();
  const [inputValue, setInputValue] = useState<string>("");

  const { data: allPollTaskList } = useAllPollTaskList();

  const handleAgentClick = (agentId: string) => {
    navigate(`/agent/${agentId}`);
  };

  const isDark = resolvedTheme === "dark";

  const suggestions = [
    {
      id: "ResearchAgent",
      title: t("home.suggestions.research.title"),
      icon: <SvgIcon name={ResearchReport} />,
      description: t("home.suggestions.research.description"),
      bgColor: isDark
        ? "bg-gradient-to-r from-[#111827]/80 from-[5.05%] to-[#1D4ED8]/35 to-[100%]"
        : "bg-gradient-to-r from-[#FFFFFF]/70 from-[5.05%] to-[#E7EFFF]/70 to-[100%]",
      decorativeGraphics: (
        <img src={isDark ? IconGroupDarkPng : IconGroupPng} alt="IconGroup" />
      ),
    },
    {
      id: "boardroom",
      title: t("home.suggestions.boardroom.title"),
      icon: <SvgIcon name={Boardroom} />,
      description: t("home.suggestions.boardroom.description"),
      bgColor: isDark
        ? "bg-gradient-to-r from-[#111827]/80 from-[5.05%] to-[#7C3AED]/30 to-[100%]"
        : "bg-gradient-to-r from-[#FFFFFF]/70 from-[5.05%] to-[#EAE8FF]/70 to-[100%]",
      decorativeGraphics: (
        <img src={isDark ? TrendDarkPng : TrendPng} alt="Trend" />
      ),
      onClick: () => navigate("/boardroom"),
    },
    {
      id: "NewsAgent",
      title: t("home.suggestions.news.title"),
      icon: <SvgIcon name={NewsPush} />,
      description: t("home.suggestions.news.description"),
      bgColor: isDark
        ? "bg-gradient-to-r from-[#111827]/80 from-[5.05%] to-[#DB2777]/25 to-[100%]"
        : "bg-gradient-to-r from-[#FFFFFF]/70 from-[5.05%] to-[#FFE7FD]/70 to-[100%]",
      decorativeGraphics: (
        <img
          src={isDark ? MessageGroupDarkPng : MessageGroupPng}
          alt="MessageGroup"
        />
      ),
    },
    {
      id: "FactorAgent",
      title: t("home.suggestions.factor.title"),
      icon: <SvgIcon name={Market} />,
      description: t("home.suggestions.factor.description"),
      bgColor: isDark
        ? "bg-gradient-to-r from-[#111827]/80 from-[5.05%] to-[#F59E0B]/25 to-[100%]"
        : "bg-gradient-to-r from-[#FFFFFF]/70 from-[5.05%] to-[#FFFBEB]/70 to-[100%]",
      decorativeGraphics: (
        <img
          src={isDark ? TrendDarkPng : TrendPng}
          alt="Factor"
          className="opacity-50"
        />
      ),
      onClick: () => navigate("/agent/FactorAgent"),
    },
  ];

  return (
    <div className="flex h-full min-w-[800px] flex-col gap-3">
      {allPollTaskList && allPollTaskList.length > 0 ? (
        <section className="flex w-full flex-1 flex-col items-center justify-between gap-4">
          <TradingViewTickerTape
            symbols={INDEX_SYMBOLS}
            theme={resolvedTheme === "dark" ? "dark" : "light"}
            locale={i18n.language}
          />

          <div className="scroll-container flex-1">
            <AgentTaskCards tasks={allPollTaskList} />
          </div>

          <ChatInputArea
            value={inputValue}
            onChange={(value) => setInputValue(value)}
            onSend={() =>
              navigate("/agent/HiStockAgent", {
                state: {
                  inputValue,
                },
              })
            }
          />
        </section>
      ) : (
        <section className="flex w-full flex-1 flex-col items-center gap-8 rounded-lg bg-card px-6 pt-12">
          <TradingViewTickerTape
            symbols={INDEX_SYMBOLS}
            theme={resolvedTheme === "dark" ? "dark" : "light"}
            locale={i18n.language}
          />

          <h1 className="mt-16 font-medium text-3xl text-foreground">
            {t("home.hello")}
          </h1>

          <ChatInputArea
            className="w-4/5 max-w-[800px]"
            value={inputValue}
            onChange={(value) => setInputValue(value)}
            onSend={() =>
              navigate("/agent/HiStockAgent", {
                state: {
                  inputValue,
                },
              })
            }
          />

          <AgentSuggestionsList
            suggestions={suggestions.map((suggestion) => ({
              ...suggestion,
              onClick: () => handleAgentClick(suggestion.id),
            }))}
          />
        </section>
      )}
    </div>
  );
}

export default Home;
