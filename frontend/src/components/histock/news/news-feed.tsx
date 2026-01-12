import { useGetMarketNews, type NewsItem } from "@/api/news";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { ExternalLink, RefreshCcw, Newspaper } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useTranslation } from "react-i18next";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";
import { useState } from "react";

interface NewsFeedProps {
    limit?: number;
}

type NewsSource = "eastmoney" | "caixin";

// biome-ignore lint: TFunction type is complex
function formatTimeAgo(dateStr: string, t: any): string {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMinutes = Math.floor(diffMs / (1000 * 60));
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffMinutes < 1) return t("news.justNow");
    if (diffMinutes < 60) return t("news.minutesAgo", { count: diffMinutes });
    if (diffHours < 24) return t("news.hoursAgo", { count: diffHours });
    if (diffDays < 7) return t("news.daysAgo", { count: diffDays });
    return date.toLocaleDateString();
}

function NewsItemCard({ item }: { item: NewsItem }) {
    const { t } = useTranslation();
    const timeAgo = formatTimeAgo(item.published_at, t);

    return (
        <a
            href={item.url || "#"}
            target="_blank"
            rel="noopener noreferrer"
            className="block group hover:bg-muted/50 rounded-lg p-3 transition-colors"
        >
            <div className="flex items-start gap-3">
                <div className="flex-1 min-w-0">
                    <h4 className="font-medium text-sm leading-tight group-hover:text-primary transition-colors line-clamp-2">
                        {item.title}
                    </h4>
                    <p className="text-muted-foreground text-xs mt-1 line-clamp-2">
                        {item.summary}
                    </p>
                    <div className="flex items-center gap-2 mt-2 text-xs text-muted-foreground">
                        <span>{timeAgo}</span>
                        {item.source && (
                            <>
                                <span>·</span>
                                <span>{item.source}</span>
                            </>
                        )}
                    </div>
                </div>
                <ExternalLink className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0" />
            </div>
        </a>
    );
}

function NewsItemSkeleton() {
    return (
        <div className="p-3 space-y-2">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-1/3" />
        </div>
    );
}

export default function NewsFeed({ limit = 30 }: NewsFeedProps) {
    const { t } = useTranslation();
    const [source, setSource] = useState<NewsSource>("eastmoney");
    const { data, isLoading, isError, refetch, isFetching } = useGetMarketNews(limit, source);

    return (
        <Card className="h-full flex flex-col">
            <CardHeader className="pb-2 flex-shrink-0">
                <div className="flex items-center justify-between">
                    <CardTitle className="text-base flex items-center gap-2">
                        <Newspaper className="h-4 w-4" />
                        {t("news.fastNews")}
                    </CardTitle>
                    <div className="flex items-center gap-2">
                        <Select value={source} onValueChange={(v) => setSource(v as NewsSource)}>
                            <SelectTrigger className="h-7 text-xs w-24">
                                <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                                <SelectItem value="eastmoney">{t("news.sources.eastmoney")}</SelectItem>
                                <SelectItem value="caixin">{t("news.sources.caixin")}</SelectItem>
                            </SelectContent>
                        </Select>
                        <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => refetch()}
                            disabled={isFetching}
                            className="h-7 w-7 p-0"
                        >
                            <RefreshCcw className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
                        </Button>
                    </div>
                </div>
            </CardHeader>
            <Separator />
            <CardContent className="flex-1 overflow-y-auto p-0">
                {isLoading ? (
                    <div className="space-y-2 p-2">
                        {Array.from({ length: 5 }).map((_, i) => (
                            <NewsItemSkeleton key={i} />
                        ))}
                    </div>
                ) : isError ? (
                    <div className="flex items-center justify-center h-32 text-muted-foreground">
                        {t("news.loadFailed")}
                    </div>
                ) : data?.items.length === 0 ? (
                    <div className="flex items-center justify-center h-32 text-muted-foreground">
                        {t("news.noNews")}
                    </div>
                ) : (
                    <div className="divide-y">
                        {data?.items.map((item: NewsItem, index: number) => (
                            <NewsItemCard key={`${item.published_at}-${index}`} item={item} />
                        ))}
                    </div>
                )}
            </CardContent>
        </Card>
    );
}
