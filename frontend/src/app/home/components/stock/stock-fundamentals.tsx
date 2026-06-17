
import type { StockDetail } from "@/types/stock";
import { useTranslation } from "react-i18next";

interface StockFundamentalsProps {
    data: StockDetail;
}

export default function StockFundamentals({ data }: StockFundamentalsProps) {
    const { t } = useTranslation();
    const { properties } = data;

    const formatNumber = (value?: string) => {
        if (!value) return "-";
        const numeric = Number(value);
        if (!Number.isFinite(numeric)) return value;
        return numeric.toFixed(2);
    };

    const formatPercent = (value?: string) => {
        if (!value) return "-";
        const numeric = Number(value);
        if (!Number.isFinite(numeric)) return value;
        return `${numeric.toFixed(2)}%`;
    };

    const formatCnyMarketCap = (value?: string) => {
        if (!value) return "-";
        const numeric = Number(value);
        if (!Number.isFinite(numeric)) return value;
        return `${(numeric / 100_000_000).toFixed(2)}亿`;
    };

    const metrics = [
        { label: t("home.stock.pe_ratio"), value: formatNumber(properties.pe_ratio) },
        { label: t("home.stock.pb_ratio"), value: formatNumber(properties.pb_ratio) },
        { label: t("home.stock.turnover_rate"), value: formatPercent(properties.turnover_rate) },
        { label: t("home.stock.volume_ratio"), value: formatNumber(properties.volume_ratio) },
        { label: t("home.stock.market_cap"), value: formatCnyMarketCap(properties.market_cap) },
        { label: t("home.stock.circulating_market_cap"), value: formatCnyMarketCap(properties.circulating_market_cap) },
        { label: t("home.stock.sector"), value: properties.sector },
        { label: t("home.stock.industry"), value: properties.industry },
    ];

    return (
        <div className="rounded-lg border bg-card p-4">
            <h3 className="mb-4 font-semibold text-lg">{t("home.stock.about")}</h3>

            <div className="grid grid-cols-2 gap-x-8 gap-y-4 md:grid-cols-4">
                {metrics.map((metric, index) => (
                    <div key={index} className="flex flex-col gap-1">
                        <span className="text-muted-foreground text-xs">{metric.label}</span>
                        <span className="font-medium text-sm">{metric.value || "-"}</span>
                    </div>
                ))}
            </div>

            {properties.business_summary && (
                <div className="mt-4 border-t pt-4">
                    <p className="text-muted-foreground text-xs leading-relaxed">
                        {properties.business_summary}
                    </p>
                </div>
            )}
        </div>
    );
}
