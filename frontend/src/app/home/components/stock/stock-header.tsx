
import { cn } from "@/lib/utils";
import type { StockDetail } from "@/types/stock";
import { ArrowDownIcon, ArrowUpIcon } from "lucide-react";
import { useTranslation } from "react-i18next";

interface StockHeaderProps {
    ticker: string;
    data: StockDetail;
}

export default function StockHeader({ ticker, data }: StockHeaderProps) {
    const { t } = useTranslation();
    const { properties } = data;
    const { display_name } = data;

    const price = parseFloat(properties.price || "0");
    const changePercent = parseFloat(properties.change_percent || "0");
    const changeAmount = parseFloat(properties.change_amount || "0");
    const isPositive = changeAmount > 0;
    const isNegative = changeAmount < 0;
    const percentText = (value?: string) => {
        if (!value) return "-";
        const numeric = Number(value);
        if (!Number.isFinite(numeric)) return value;
        return `${numeric.toFixed(2)}%`;
    };

    // Color logic: Red for up, Green for down (Chinese style) 
    // TODO: Make this configurable based on locale
    const textColor = isPositive
        ? "text-red-500"
        : isNegative
            ? "text-green-500"
            : "text-foreground";

    return (
        <div className="flex flex-col gap-4">
            <div className="flex items-end justify-between">
                <div>
                    <div className="flex items-center gap-2">
                        <h1 className="font-bold text-2xl">{display_name}</h1>
                        <span className="rounded bg-muted px-2 py-0.5 text-muted-foreground text-xs font-mono">
                            {ticker}
                        </span>
                    </div>
                    <div className="mt-2 flex items-baseline gap-4">
                        <span className={cn("font-bold text-4xl", textColor)}>
                            {price.toFixed(2)}
                        </span>
                        <div className={cn("flex items-center gap-1 text-lg font-medium", textColor)}>
                            {isPositive && <ArrowUpIcon className="h-5 w-5" />}
                            {isNegative && <ArrowDownIcon className="h-5 w-5" />}
                            <span>{changeAmount.toFixed(2)}</span>
                            <span>({changePercent.toFixed(2)}%)</span>
                        </div>
                    </div>
                </div>
                <div className="text-right">
                    {/* Add market status or time here if needed */}
                </div>
            </div>

            {/* OHLC Row */}
            <div className="grid grid-cols-4 gap-4 rounded-lg bg-muted/50 p-3 text-sm">
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.open")}</span>
                    <span className={parseFloat(properties.open || "0") > parseFloat(properties.prev_close || "0") ? "text-red-500" : "text-green-500"}>
                        {properties.open}
                    </span>
                </div>
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.high")}</span>
                    <span className="text-red-500">{properties.high}</span>
                </div>
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.volume")}</span>
                    <span>{properties.volume}</span>
                </div>
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.turnover")}</span>
                    <span>{properties.turnover}</span>
                </div>
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.prev_close")}</span>
                    <span>{properties.prev_close}</span>
                </div>
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.low")}</span>
                    <span className="text-green-500">{properties.low}</span>
                </div>
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.amplitude")}</span>
                    <span>{percentText(properties.amplitude)}</span>
                </div>
                <div className="flex justify-between">
                    <span className="text-muted-foreground">{t("home.stock.turnover_rate")}</span>
                    <span>{percentText(properties.turnover_rate)}</span>
                </div>
            </div>
        </div>
    );
}
