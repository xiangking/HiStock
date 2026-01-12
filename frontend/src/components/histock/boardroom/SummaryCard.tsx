import { DebateSummary } from "@/types/boardroom";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface SummaryCardProps {
    summary: DebateSummary;
}

export function SummaryCard({ summary }: SummaryCardProps) {
    return (
        <div className="bg-card w-full rounded-xl border p-6 shadow-sm">
            <div className="mb-4 flex items-center justify-between border-b pb-4">
                <div>
                    <h2 className="text-2xl font-bold">辩论总结报告</h2>
                    <p className="text-muted-foreground">
                        {summary.stock_name} ({summary.stock_code})
                    </p>
                </div>
                <div className="flex gap-4">
                    <div className="text-center">
                        <div className="text-green-500 font-bold text-xl">
                            {summary.bullish_count}
                        </div>
                        <div className="text-xs text-muted-foreground">看多</div>
                    </div>
                    <div className="text-center">
                        <div className="text-red-500 font-bold text-xl">
                            {summary.bearish_count}
                        </div>
                        <div className="text-xs text-muted-foreground">看空</div>
                    </div>
                    <div className="text-center">
                        <div className="text-gray-500 font-bold text-xl">
                            {summary.neutral_count}
                        </div>
                        <div className="text-xs text-muted-foreground">观望</div>
                    </div>
                </div>
            </div>

            <div className="prose dark:prose-invert max-w-none">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {summary.summary_text}
                </ReactMarkdown>
            </div>

            <div className="mt-4 border-t pt-4 text-xs text-muted-foreground text-center">
                *以上分析仅供参考，不构成任何投资建议。*
            </div>
        </div>
    );
}
