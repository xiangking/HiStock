import { FC } from "react";
import { useTranslation } from "react-i18next";
import { FactorDef, useDeleteFactor } from "@/api/factor";
import {
    Card,
    CardContent,
    CardDescription,
    CardFooter,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Play, Trash2 } from "lucide-react";
import { useNavigate } from "react-router";
import { toast } from "sonner";

interface FactorCardProps {
    factor: FactorDef;
}

export const FactorCard: FC<FactorCardProps> = ({ factor }) => {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const { mutate: deleteFactor } = useDeleteFactor();

    const handleMockAnalyze = () => {
        // Navigate with MOCK symbol for simulated analysis
        navigate("/agent/FactorAgent", {
            state: {
                attachedFactor: factor,
                inputValue: `请用 ${factor.name} 因子分析 MOCK 股票`
            }
        });
    };

    const handleRealAnalyze = () => {
        // Navigate with prompt for real stock symbol
        navigate("/agent/FactorAgent", {
            state: {
                attachedFactor: factor,
                inputValue: `请用 ${factor.name} 因子分析 [请输入股票代码] 股票`
            }
        });
    };

    const handleDelete = () => {
        if (confirm(t("factorMarket.deleteConfirm", { name: factor.name }))) {
            deleteFactor(factor.id, {
                onSuccess: () => toast.success(t("factorMarket.deleteSuccess")),
                onError: (err: any) => toast.error(err.message || t("factorMarket.deleteFailed"))
            });
        }
    };

    return (
        <Card className="flex h-full flex-col hover:shadow-md transition-shadow relative group">
            <CardHeader className="pb-2">
                <div className="flex justify-between items-start">
                    <CardTitle className="text-lg font-semibold">{factor.name}</CardTitle>
                    <Badge variant="secondary" className="text-xs">
                        {factor.category}
                    </Badge>
                </div>
                <CardDescription className="line-clamp-2 text-sm mt-1">
                    {factor.description}
                </CardDescription>
            </CardHeader>
            <CardContent className="flex-1 pb-2">
                <div className="bg-muted/50 p-2 rounded-md text-xs font-mono break-all text-muted-foreground">
                    {factor.formula}
                </div>
            </CardContent>
            <CardFooter className="pt-2 gap-1.5">
                <Button
                    variant="outline"
                    className="flex-1 gap-1.5 text-xs"
                    size="sm"
                    onClick={handleMockAnalyze}
                >
                    <Play className="size-3" />
                    {t("factorMarket.analyzeMock")}
                </Button>
                <Button
                    className="flex-1 gap-1.5 text-xs"
                    size="sm"
                    onClick={handleRealAnalyze}
                >
                    <Play className="size-3" />
                    {t("factorMarket.analyzeReal")}
                </Button>
                {!factor.is_system && (
                    <Button
                        variant="ghost"
                        size="icon"
                        className="size-8 text-destructive transition-colors hover:bg-destructive/10"
                        onClick={handleDelete}
                    >
                        <Trash2 className="size-4" />
                    </Button>
                )}
            </CardFooter>
        </Card>
    );
};
