import { memo } from "react";
import { useGetStockPrice } from "@/api/stock";
import { cn, formatChange, getChangeType } from "@/lib/utils";
import { useStockColors } from "@/store/settings-store";

const DYNAMIC_TICKERS = [
  { ticker: "SSE:000001", label: "上证指数" },
  { ticker: "SZSE:399001", label: "深证成指" },
  { ticker: "SZSE:399006", label: "创业板指" },
  { ticker: "SSE:000300", label: "沪深300" },
  { ticker: "SSE:000688", label: "科创50" },
  { ticker: "SSE:600000", label: "浦发银行" },
  { ticker: "SZSE:000001", label: "平安银行" },
  { ticker: "SZSE:300750", label: "宁德时代" },
];

function StockDynamicItem({
  ticker,
  label,
}: {
  ticker: string;
  label: string;
}) {
  const stockColors = useStockColors();
  const { data, isLoading } = useGetStockPrice({ ticker });
  const changeType = getChangeType(data?.change_percent);
  const isPositive = (data?.change_percent ?? 0) > 0;
  const isNegative = (data?.change_percent ?? 0) < 0;
  const priceText =
    data?.price.toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }) ?? "--";

  return (
    <div className="flex h-11 shrink-0 items-center gap-2 border-r px-5">
      <span className="whitespace-nowrap font-semibold text-foreground text-sm">
        {label}
      </span>
      <span className="whitespace-nowrap font-mono text-muted-foreground text-xs">
        {ticker}
      </span>
      <span className="whitespace-nowrap font-semibold text-sm">
        {isLoading ? "--" : priceText}
      </span>
      <span
        className="whitespace-nowrap font-semibold text-xs"
        style={{ color: stockColors[changeType] }}
      >
        {isPositive ? "▲ " : isNegative ? "▼ " : ""}
        {formatChange(data?.change_percent, "%")}
      </span>
    </div>
  );
}

function StockDynamics({ className }: { className?: string }) {
  const tapeItems = [...DYNAMIC_TICKERS, ...DYNAMIC_TICKERS];

  return (
    <section
      className={cn(
        "ticker-tape-viewport w-full rounded-md border bg-background shadow-xs",
        className,
      )}
      aria-label="Stock dynamics"
    >
      <div className="ticker-tape-track flex items-center">
        {tapeItems.map((item, index) => (
          <StockDynamicItem key={`${item.ticker}-${index}`} {...item} />
        ))}
      </div>
    </section>
  );
}

export default memo(StockDynamics);
