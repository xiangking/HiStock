import { useEffect, useRef } from "react";
import { RoundTable } from "@/components/histock/boardroom/RoundTable";
import { ChatStream } from "@/components/histock/boardroom/ChatStream";
import { SummaryCard } from "@/components/histock/boardroom/SummaryCard";
import { MasterPersona } from "@/types/boardroom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useGetBoardroomMasters } from "@/api/boardroom";
import { FactorDef, useGetFactors } from "@/api/factor";
import { toast } from "sonner";
import { useTranslation } from "react-i18next";
import { Loader2, Play, Square, Settings2, MessageSquare, BarChart3 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
    Popover,
    PopoverContent,
    PopoverTrigger,
} from "@/components/ui/popover";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useBoardroomStore } from "@/stores/boardroom";

// Predefined debate topics - keys for i18n
const PREDEFINED_TOPIC_KEYS = [
    "valuation",
    "growth",
    "risk",
    "moat",
    "buyTiming",
    "sellTiming",
];

export default function BoardroomPage() {
    const {
        stockCode,
        messages,
        isDebating,
        currentSpeakerId,
        summary,
        selectedMasterIds,
        topicMode,
        selectedTopic,
        customTopic,
        selectedFactors,
        setStockCode,
        setSelectedMasterIds,
        setTopicMode,
        setSelectedTopic,
        setCustomTopic,
        setSelectedFactors,
        startDebate,
        stopDebate,
        clearDebate
    } = useBoardroomStore();

    const { t } = useTranslation();
    const { data: masters, isLoading: isLoadingMasters } = useGetBoardroomMasters();
    const { data: factors = [], isLoading: isLoadingFactors } = useGetFactors();
    const scrollRef = useRef<HTMLDivElement>(null);

    // Initialize selected masters when data loaded
    useEffect(() => {
        if (masters && selectedMasterIds.length === 0) {
            // Default select first 3
            setSelectedMasterIds(masters.slice(0, 3).map(m => m.id));
        }
    }, [masters, selectedMasterIds.length, setSelectedMasterIds]);

    // Auto scroll to bottom of chat
    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
    }, [messages]);

    const handleStartDebate = () => {
        // clearDebate logic is handled inside startDebate or manually before?
        // Actually the store's startDebate handles reset.
        // But if we want to "Clear history" explicitly, users can do that.
        // For "Start", we just call startDebate.
        startDebate();
    };

    const toggleMaster = (id: string) => {
        const newIds = selectedMasterIds.includes(id)
            ? selectedMasterIds.filter(mid => mid !== id)
            : [...selectedMasterIds, id];
        setSelectedMasterIds(newIds);
    };

    const toggleFactor = (factor: FactorDef) => {
        const isSelected = selectedFactors.some(f => f.id === factor.id);
        let newFactors: FactorDef[];

        if (isSelected) {
            newFactors = selectedFactors.filter(f => f.id !== factor.id);
        } else {
            newFactors = [...selectedFactors, factor];
            if (newFactors.length > 3) {
                toast.warning(t("boardroom.factorWarning"), {
                    description: t("boardroom.factorWarningDesc", { count: newFactors.length }),
                });
            }
        }
        setSelectedFactors(newFactors);
    };

    return (
        <div className="container mx-auto max-w-6xl h-[calc(100vh-1rem)] py-4 px-4 flex flex-col">
            {/* Header Section - More Compact */}
            <div className="flex-none flex flex-col md:flex-row md:items-center justify-between gap-4 mb-4">
                <div>
                    <div className="flex items-center gap-3">
                        <h1 className="text-2xl font-extrabold tracking-tight bg-gradient-to-r from-primary to-primary/60 bg-clip-text text-transparent">
                            {t("boardroom.title")}
                        </h1>
                    </div>
                </div>

                <div className="flex items-center gap-3 bg-card p-1.5 rounded-xl border shadow-sm">
                    <div className="relative group">
                        <Input
                            placeholder={t("boardroom.stockCode")}
                            value={stockCode}
                            onChange={(e) => setStockCode(e.target.value)}
                            className="w-40 pl-4 h-9 border-none bg-muted focus-visible:ring-1 focus-visible:ring-primary/30 transition-all rounded-lg font-medium text-sm"
                        />
                    </div>

                    <div className="h-6 w-px bg-border/60" />

                    <Popover>
                        <PopoverTrigger asChild>
                            <Button variant="ghost" size="sm" className="h-9 gap-2 text-muted-foreground hover:text-foreground">
                                <MessageSquare className="size-4" />
                                <span className="max-w-[120px] truncate hidden md:inline-block">
                                    {topicMode === "preset" ? (selectedTopic || t("boardroom.presetTopics")) : (customTopic || t("boardroom.customTopic"))}
                                </span>
                            </Button>
                        </PopoverTrigger>
                        <PopoverContent className="w-80 p-4" align="start">
                            <Tabs value={topicMode} onValueChange={(v) => setTopicMode(v as "preset" | "custom")}>
                                <TabsList className="w-full grid grid-cols-2 mb-4">
                                    <TabsTrigger value="preset">{t("boardroom.presetTopics")}</TabsTrigger>
                                    <TabsTrigger value="custom">{t("boardroom.custom")}</TabsTrigger>
                                </TabsList>
                                <TabsContent value="preset" className="space-y-2">
                                    {PREDEFINED_TOPIC_KEYS.map((topicKey) => {
                                        const topicText = t(`boardroom.topics.${topicKey}`);
                                        return (
                                            <div
                                                key={topicKey}
                                                className={`p-2 rounded-md cursor-pointer text-sm hover:bg-muted ${selectedTopic === topicKey ? "bg-muted font-medium" : ""}`}
                                                onClick={() => {
                                                    setSelectedTopic(topicKey);
                                                }}
                                            >
                                                {topicText}
                                            </div>
                                        )
                                    })}
                                </TabsContent>
                                <TabsContent value="custom" className="space-y-4">
                                    <div className="space-y-2">
                                        <Label>{t("boardroom.customTopic")}</Label>
                                        <Input
                                            placeholder={t("boardroom.enterTopic")}
                                            value={customTopic}
                                            onChange={(e) => setCustomTopic(e.target.value)}
                                        />
                                        <p className="text-xs text-muted-foreground">
                                            {t("boardroom.topicExample")}
                                        </p>
                                    </div>
                                </TabsContent>
                            </Tabs>
                        </PopoverContent>
                    </Popover>

                    <Popover>
                        <PopoverTrigger asChild>
                            <Button variant="ghost" size="sm" className={`h-9 gap-2 ${selectedFactors.length > 0 ? "text-primary bg-primary/10 hover:bg-primary/20" : "text-muted-foreground hover:text-foreground"}`}>
                                <BarChart3 className="size-4" />
                                <span className="hidden md:inline-block">
                                    {selectedFactors.length > 0 ? t("boardroom.factors", { count: selectedFactors.length }) : t("boardroom.addFactors")}
                                </span>
                            </Button>
                        </PopoverTrigger>
                        <PopoverContent className="w-64 p-4" align="start">
                            <div className="space-y-4">
                                <div className="space-y-2">
                                    <h4 className="font-semibold leading-none">{t("boardroom.quantFactors")}</h4>
                                    <p className="text-xs text-muted-foreground">{t("boardroom.factorsHint")}</p>
                                </div>
                                <div className="space-y-2 max-h-[200px] overflow-y-auto">
                                    {isLoadingFactors ? (
                                        <div className="py-6 text-center text-sm text-muted-foreground flex justify-center">
                                            <Loader2 className="size-4 animate-spin" />
                                        </div>
                                    ) : (
                                        factors.map((factor: FactorDef) => {
                                            const isSelected = selectedFactors.some(f => f.id === factor.id);
                                            return (
                                                <div
                                                    key={factor.id}
                                                    className="flex items-center space-x-3 rounded-md p-2 hover:bg-muted/50 transition-colors cursor-pointer"
                                                    onClick={() => toggleFactor(factor)}
                                                >
                                                    <Checkbox
                                                        id={factor.id}
                                                        checked={isSelected}
                                                        onCheckedChange={() => toggleFactor(factor)}
                                                    />
                                                    <div className="grid gap-1.5 leading-none">
                                                        <Label
                                                            htmlFor={factor.id}
                                                            className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70 cursor-pointer"
                                                        >
                                                            {factor.name}
                                                        </Label>
                                                        <span className="text-xs text-muted-foreground line-clamp-1">{factor.formula}</span>
                                                    </div>
                                                </div>
                                            );
                                        })
                                    )}
                                </div>
                            </div>
                        </PopoverContent>
                    </Popover>

                    <Popover>
                        <PopoverTrigger asChild>
                            <Button variant="outline" size="icon" className="h-9 w-9 rounded-lg shrink-0">
                                <Settings2 className="size-4" />
                            </Button>
                        </PopoverTrigger>
                        <PopoverContent className="w-80 p-4 rounded-2xl shadow-xl border-border/50" align="end">
                            <div className="space-y-4">
                                <div className="space-y-2">
                                    <h4 className="font-semibold text-lg leading-none">{t("boardroom.participants")}</h4>
                                    <p className="text-sm text-muted-foreground">{t("boardroom.participantsHint")}</p>
                                </div>
                                <div className="grid gap-2 max-h-[300px] overflow-y-auto pr-2">
                                    {isLoadingMasters ? (
                                        <div className="flex items-center justify-center py-4">
                                            <Loader2 className="size-6 animate-spin text-muted-foreground" />
                                        </div>
                                    ) : (
                                        masters?.map((master) => (
                                            <div
                                                key={master.id}
                                                className="flex items-center space-x-3 rounded-xl p-2 hover:bg-muted/50 transition-colors cursor-pointer"
                                                onClick={() => toggleMaster(master.id)}
                                            >
                                                <Checkbox
                                                    id={master.id}
                                                    checked={selectedMasterIds.includes(master.id)}
                                                    onCheckedChange={() => toggleMaster(master.id)}
                                                    className="rounded-md"
                                                />
                                                <div className="flex-1 space-y-0.5">
                                                    <Label htmlFor={master.id} className="text-sm font-semibold cursor-pointer">
                                                        {master.name}
                                                    </Label>
                                                    <p className="text-xs text-muted-foreground line-clamp-1">
                                                        {master.description}
                                                    </p>
                                                </div>
                                            </div>
                                        ))
                                    )}
                                </div>
                            </div>
                        </PopoverContent>
                    </Popover>

                    {isDebating ? (
                        <Button
                            variant="destructive"
                            onClick={stopDebate}
                            className="h-9 px-4 rounded-lg font-bold flex items-center gap-2 shadow-sm text-sm"
                        >
                            <Square className="size-3.5 fill-current" />
                            {t("boardroom.stop")}
                        </Button>
                    ) : (
                        <Button
                            onClick={handleStartDebate}
                            className="h-9 px-4 rounded-lg font-bold flex items-center gap-2 shadow-sm text-sm"
                            disabled={isLoadingMasters}
                        >
                            <Play className="size-3.5 fill-current" />
                            {t("boardroom.start")}
                        </Button>
                    )}
                </div>
            </div>

            {/* Main Content Area - Full Height Flex */}
            <div className="flex-1 min-h-0 flex flex-col gap-4">
                {/* Round Table Section - Compact */}
                <div className="flex-none bg-card rounded-[2rem] border shadow-sm p-3 backdrop-blur-sm bg-opacity-50">
                    <RoundTable
                        participants={masters?.filter(m => selectedMasterIds.includes(m.id)) || []}
                        currentSpeakerId={currentSpeakerId}
                    />
                </div>

                {/* Chat Stream Section - Grows to fill remaining space */}
                <div className="flex-1 min-h-0 flex flex-col relative">
                    <div className="absolute inset-0 flex flex-col rounded-3xl border bg-card/60 backdrop-blur-xl shadow-inner overflow-hidden">
                        <div className="flex-none flex items-center justify-between px-6 py-3 border-b bg-card/40">
                            <div className="flex items-center gap-2">
                                <div className={`size-2 rounded-full ${isDebating ? 'bg-green-500 animate-pulse' : 'bg-muted-foreground/30'}`} />
                                <span className="text-sm font-semibold text-muted-foreground">
                                    {isDebating ? t("boardroom.liveStream") : t("boardroom.ready")}
                                </span>
                            </div>
                            <div className="text-xs text-muted-foreground font-medium">
                                {t("boardroom.messages", { count: messages.length })}
                            </div>
                        </div>

                        <div ref={scrollRef} className="flex-1 overflow-y-auto custom-scrollbar p-6">
                            {messages.length > 0 ? (
                                <ChatStream messages={messages} />
                            ) : isDebating ? (
                                <div className="h-full flex flex-col items-center justify-center text-center space-y-4 px-12">
                                    <div className="size-14 rounded-2xl bg-primary/10 flex items-center justify-center">
                                        <Loader2 className="size-6 text-primary animate-spin" />
                                    </div>
                                    <div className="space-y-1">
                                        <h3 className="text-lg font-bold">{t("boardroom.preparing")}</h3>
                                        <p className="text-muted-foreground text-xs max-w-xs mx-auto">
                                            {selectedFactors.length > 0
                                                ? t("boardroom.preparingFactors")
                                                : t("boardroom.preparingData")
                                            }
                                        </p>
                                    </div>
                                </div>
                            ) : (
                                <div className="h-full flex flex-col items-center justify-center text-center space-y-4 px-12">
                                    <div className="size-14 rounded-2xl bg-muted flex items-center justify-center">
                                        <Play className="size-6 text-muted-foreground/50" />
                                    </div>
                                    <div className="space-y-1">
                                        <h3 className="text-lg font-bold">{t("boardroom.emptyTitle")}</h3>
                                        <p className="text-muted-foreground text-xs max-w-xs mx-auto">
                                            {t("boardroom.emptyDesc")}
                                        </p>
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {summary && (
                    <div className="flex-none animate-in fade-in slide-in-from-bottom-4 duration-500 pb-2">
                        <SummaryCard summary={summary} />
                    </div>
                )}
            </div>
        </div>
    );
}
