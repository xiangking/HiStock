import { useTranslation } from "react-i18next";
import { useGetFactors } from "@/api/factor";
import { FactorCard } from "./components/factor-card";
import { FactorReference } from "./components/factor-reference";
import { CreateFactorDialog } from "./components/create-factor-dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Button } from "@/components/ui/button";
import { Loader2, ChevronDown, HelpCircle } from "lucide-react";
import { useState } from "react";

export default function FactorMarket() {
    const { t } = useTranslation();
    const { data: factors = [], isLoading } = useGetFactors();
    const [isReferenceOpen, setIsReferenceOpen] = useState(false);

    const categories: string[] = [t("factorMarket.all"), ...Array.from(new Set(factors.map((f: any) => f.category)))];

    if (isLoading) {
        return (
            <div className="flex size-full items-center justify-center">
                <Loader2 className="size-8 animate-spin text-muted-foreground" />
            </div>
        );
    }

    return (
        <div className="flex size-full flex-col items-center justify-start gap-6 bg-card pt-8 px-8 overflow-y-auto">
            {/* Page Title */}
            <div className="w-full max-w-6xl flex justify-between items-end gap-2">
                <div className="flex flex-col gap-2">
                    <h1 className="text-3xl font-bold tracking-tight">
                        {t("factorMarket.title")}
                    </h1>
                    <p className="text-muted-foreground">
                        {t("factorMarket.description")}
                    </p>
                </div>
                <div className="flex items-center gap-2">
                    <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setIsReferenceOpen(!isReferenceOpen)}
                        className="gap-1.5"
                    >
                        <HelpCircle className="size-4" />
                        {t("factorMarket.reference.button", "公式参考")}
                        <ChevronDown className={`size-4 transition-transform ${isReferenceOpen ? "rotate-180" : ""}`} />
                    </Button>
                    <CreateFactorDialog />
                </div>
            </div>

            {/* Reference Section (Collapsible) */}
            <Collapsible open={isReferenceOpen} onOpenChange={setIsReferenceOpen} className="w-full max-w-6xl">
                <CollapsibleContent className="pb-4">
                    <FactorReference />
                </CollapsibleContent>
            </Collapsible>

            <div className="w-full max-w-6xl flex-1">
                <Tabs defaultValue={t("factorMarket.all")} className="w-full">
                    <TabsList className="mb-6">
                        {categories.map(cat => (
                            <TabsTrigger key={cat} value={cat}>{cat}</TabsTrigger>
                        ))}
                    </TabsList>

                    {categories.map(cat => (
                        <TabsContent key={cat} value={cat} className="mt-0">
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 pb-8">
                                {factors
                                    .filter((f: any) => cat === t("factorMarket.all") || f.category === cat)
                                    .map((factor: any) => (
                                        <FactorCard key={factor.id} factor={factor} />
                                    ))
                                }
                            </div>
                        </TabsContent>
                    ))}
                </Tabs>
            </div>
        </div>
    );
}
