import { useTranslation } from "react-i18next";
import { useGetFactorReference, FACTOR_FUNCTIONS, VARIABLE_SUFFIXES } from "@/api/factor";
import {
    Accordion,
    AccordionContent,
    AccordionItem,
    AccordionTrigger,
} from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Code, Clock, Variable, FunctionSquare, Layers } from "lucide-react";

export function FactorReference() {
    const { t } = useTranslation();
    const { variables, intervals, functions, isLoading } = useGetFactorReference();

    if (isLoading) {
        return null;
    }

    return (
        <Card className="w-full">
            <CardHeader className="pb-3">
                <CardTitle className="flex items-center gap-2 text-lg">
                    <Code className="size-5" />
                    {t("factorMarket.reference.title", "公式参考")}
                </CardTitle>
                <CardDescription>
                    {t("factorMarket.reference.description", "可用的变量、函数和时间周期")}
                </CardDescription>
            </CardHeader>
            <CardContent className="pt-0">
                <Accordion type="multiple" className="w-full" defaultValue={["variables"]}>
                    {/* Variables Section */}
                    <AccordionItem value="variables">
                        <AccordionTrigger className="text-sm font-medium">
                            <span className="flex items-center gap-2">
                                <Variable className="size-4" />
                                {t("factorMarket.reference.variables", "数据变量")}
                            </span>
                        </AccordionTrigger>
                        <AccordionContent>
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2">
                                {variables && Object.entries(variables).map(([name, desc]) => (
                                    <div key={name} className="flex items-start gap-2 p-2 rounded-md bg-muted/50">
                                        <Badge variant="secondary" className="font-mono text-xs shrink-0">
                                            {name}
                                        </Badge>
                                        <span className="text-xs text-muted-foreground">{desc}</span>
                                    </div>
                                ))}
                            </div>
                        </AccordionContent>
                    </AccordionItem>

                    {/* Multi-Timeframe Suffixes Section */}
                    <AccordionItem value="suffixes">
                        <AccordionTrigger className="text-sm font-medium">
                            <span className="flex items-center gap-2">
                                <Layers className="size-4" />
                                {t("factorMarket.reference.suffixes", "多周期后缀")}
                            </span>
                        </AccordionTrigger>
                        <AccordionContent>
                            <div className="space-y-3 pt-2">
                                <p className="text-xs text-muted-foreground">
                                    在变量后添加后缀可访问不同时间周期的数据，例如：<code className="bg-muted px-1 rounded">CLOSE_5M</code>、<code className="bg-muted px-1 rounded">VOLUME_1D</code>
                                </p>
                                <div className="flex flex-wrap gap-2">
                                    {Object.entries(VARIABLE_SUFFIXES).map(([suffix, desc]) => (
                                        <div key={suffix} className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-muted/50">
                                            <Badge variant="outline" className="font-mono text-xs">
                                                {suffix}
                                            </Badge>
                                            <span className="text-xs text-muted-foreground">{desc}</span>
                                        </div>
                                    ))}
                                </div>
                                <div className="text-xs text-muted-foreground border-l-2 border-primary/30 pl-2 mt-2">
                                    <strong>示例：</strong> <code className="bg-muted px-1 rounded">CLOSE_5M &gt; MA(CLOSE_5M, 20)</code> 使用5分钟数据
                                </div>
                            </div>
                        </AccordionContent>
                    </AccordionItem>

                    {/* Functions Section */}
                    <AccordionItem value="functions">
                        <AccordionTrigger className="text-sm font-medium">
                            <span className="flex items-center gap-2">
                                <FunctionSquare className="size-4" />
                                {t("factorMarket.reference.functions", "指标函数")}
                            </span>
                        </AccordionTrigger>
                        <AccordionContent>
                            <div className="grid grid-cols-1 gap-2 pt-2">
                                {Object.entries(functions).map(([signature, desc]) => (
                                    <div key={signature} className="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-2 p-2 rounded-md bg-muted/50">
                                        <Badge variant="outline" className="font-mono text-xs w-fit">
                                            {signature}
                                        </Badge>
                                        <span className="text-xs text-muted-foreground">{desc}</span>
                                    </div>
                                ))}
                            </div>
                        </AccordionContent>
                    </AccordionItem>

                    {/* Intervals Section */}
                    <AccordionItem value="intervals">
                        <AccordionTrigger className="text-sm font-medium">
                            <span className="flex items-center gap-2">
                                <Clock className="size-4" />
                                {t("factorMarket.reference.intervals", "时间周期")}
                            </span>
                        </AccordionTrigger>
                        <AccordionContent>
                            <div className="flex flex-wrap gap-2 pt-2">
                                {intervals && Object.entries(intervals).map(([code, desc]) => (
                                    <div key={code} className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-muted/50">
                                        <Badge variant="secondary" className="font-mono text-xs">
                                            {code}
                                        </Badge>
                                        <span className="text-xs text-muted-foreground">{desc}</span>
                                    </div>
                                ))}
                            </div>
                        </AccordionContent>
                    </AccordionItem>
                </Accordion>
            </CardContent>
        </Card>
    );
}

