import BackButton from "@histock/button/back-button";
import { useTheme } from "next-themes";
import { memo } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";
import { useGetStockDetail, useRemoveStockFromWatchlist } from "@/api/stock";
import TradingViewAdvancedChart from "@/components/tradingview/tradingview-advanced-chart";
import { Button } from "@/components/ui/button";
import LinkButton from "@/components/histock/button/link-button";
import StockFundamentals from "./components/stock/stock-fundamentals";
import StockHeader from "./components/stock/stock-header";
import type { Route } from "./+types/stock";

function Stock() {
  const { t, i18n } = useTranslation();
  const { resolvedTheme } = useTheme();
  const { stockId } = useParams<Route.LoaderArgs["params"]>();
  const navigate = useNavigate();
  // Use stockId as ticker to fetch real data from API
  const ticker = stockId || "";

  // Fetch stock detail data
  const {
    data: stockDetailData,
    isLoading: isDetailLoading,
    error: detailError,
  } = useGetStockDetail({
    ticker,
  });

  const { mutateAsync: removeStockMutation, isPending: isRemovingStock } =
    useRemoveStockFromWatchlist();

  const handleRemoveStock = async () => {
    try {
      await removeStockMutation(ticker);
      navigate(-1);
    } catch (error) {
      console.error("Failed to remove stock from watchlist:", error);
    }
  };

  // Handle error states
  if (detailError) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="text-lg text-red-500">
          {t("home.stock.error", { message: detailError?.message })}
        </div>
      </div>
    );
  }

  // Map internal locale to TradingView locale
  const getTradingViewLocale = (locale: string) => {
    if (locale.startsWith("zh")) return "zh";
    if (locale.startsWith("ja")) return "ja";
    return "en";
  };

  return (
    <div className="flex h-full flex-col gap-6 bg-card px-8 py-6">
      <div className="flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <BackButton />
          <Button
            variant="secondary"
            size="sm"
            className="text-muted-foreground"
            onClick={handleRemoveStock}
            disabled={isRemovingStock}
          >
            {isRemovingStock
              ? t("home.stock.removing")
              : t("home.stock.remove")}
          </Button>
        </div>

        {stockDetailData ? (
          <StockHeader ticker={ticker} data={stockDetailData} />
        ) : (
          <div className="flex flex-col items-center gap-2 py-6">
            <div className="size-6 animate-spin rounded-full border-2 border-muted border-t-primary" />
            <p className="text-muted-foreground text-sm">{t("home.stock.dataLoading")}</p>
            <p className="text-xs text-muted-foreground/70">{t("home.stock.estimatedTime")}</p>
          </div>
        )}
      </div>

      <div className="w-full">
        <TradingViewAdvancedChart
          ticker={ticker}
          interval="D"
          minHeight={500}
          theme={resolvedTheme === "dark" ? "dark" : "light"}
          locale={getTradingViewLocale(i18n.language)}
          timezone="UTC"
        />
      </div>

      {stockDetailData ? (
        <StockFundamentals data={stockDetailData} />
      ) : (
        <div className="flex flex-col items-center gap-2 py-6">
          <div className="size-5 animate-spin rounded-full border-2 border-muted border-t-primary" />
          <p className="text-muted-foreground text-sm">{t("home.stock.dataLoading")}</p>
        </div>
      )}
    </div>
  );
}

export default memo(Stock);
