import { memo, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";
import { useGetStockPrice, useGetWatchlist } from "@/api/stock";
import {
  StockMenu,
  StockMenuHeader,
  StockMenuListItem,
} from "@/components/histock/menus/stock-menus";
import type { Stock } from "@/types/stock";

interface StockItemProps {
  stock: Stock;
  isActive: boolean;
}

const StockItem = memo(function StockItem({ stock, isActive }: StockItemProps) {
  const { data: stockPrice } = useGetStockPrice({ ticker: stock.ticker });

  const transformedStock = useMemo(
    () => ({
      symbol: stock.symbol,
      companyName: stock.display_name,
      price: stockPrice?.price_formatted ?? "N/A",
      changePercent: stockPrice?.change_percent,
    }),
    [stock, stockPrice],
  );

  return (
    <StockMenuListItem
      stock={transformedStock}
      to={`/home/stock/${encodeURIComponent(stock.ticker)}`}
      isActive={isActive}
      replace={false}
    />
  );
});

function StockList() {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const { data: stockList } = useGetWatchlist();

  const stockData = useMemo(() => {
    return stockList?.flatMap((group) => group.items) ?? [];
  }, [stockList]);

  const stockTicker = decodeURIComponent(pathname.split("/")[3] || "");

  return (
    <StockMenu className="h-full">
      <StockMenuHeader>{t("home.watchlist")}</StockMenuHeader>
      <div className="scroll-container">
        {stockData?.map((stock) => (
          <StockItem
            key={stock.ticker}
            stock={stock}
            isActive={stockTicker === stock.ticker}
          />
        ))}
      </div>
    </StockMenu>
  );
}

export default memo(StockList);
