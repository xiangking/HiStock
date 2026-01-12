
import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Plus, Trash2, Edit2, Bot, Pin, PinOff } from "lucide-react";

import { useGetBoardroomMasters, useDeleteMaster } from "@/api/boardroom";
import { Button } from "@/components/ui/button";
import { Item, ItemGroup, ItemContent, ItemTitle, ItemMedia } from "@/components/ui/item";
import { cn } from "@/lib/utils";
import type { MasterPersona } from "@/types/boardroom";
import { MasterDialog } from "./master-dialog";
import {
    AlertDialog,
    AlertDialogAction,
    AlertDialogCancel,
    AlertDialogContent,
    AlertDialogDescription,
    AlertDialogFooter,
    AlertDialogHeader,
    AlertDialogTitle,
    AlertDialogTrigger,
} from "@/components/ui/alert-dialog"

import { useNavigate, useSearchParams } from "react-router";

// ... (inside component)
export function MasterList() {
    const { t } = useTranslation();
    const { data: masters = [], isLoading } = useGetBoardroomMasters();
    const { mutate: deleteMaster } = useDeleteMaster();
    const [searchParams, setSearchParams] = useSearchParams();
    const navigate = useNavigate();

    const [selectedMaster, setSelectedMaster] = useState<MasterPersona | undefined>(undefined);
    const [isDialogOpen, setIsDialogOpen] = useState(false);

    // Auto-open dialog if action=create
    useEffect(() => {
        if (searchParams.get("action") === "create") {
            setSelectedMaster(undefined);
            setIsDialogOpen(true);
            // Clear the param so it doesn't reopen on refresh/navigation back
            setSearchParams((prev) => {
                const newParams = new URLSearchParams(prev);
                newParams.delete("action");
                return newParams;
            }, { replace: true });
        }
    }, [searchParams, setSearchParams]);

    // Sidebar visibility state
    const [hiddenAgents, setHiddenAgents] = useState<string[]>(() => {
        try {
            const stored = localStorage.getItem("sidebar_hidden_agents");
            return stored ? JSON.parse(stored) : [];
        } catch { return []; }
    });

    useEffect(() => {
        const handleVisibilityChange = () => {
            try {
                const stored = localStorage.getItem("sidebar_hidden_agents");
                setHiddenAgents(stored ? JSON.parse(stored) : []);
            } catch { }
        };
        window.addEventListener("sidebar-visibility-change", handleVisibilityChange);
        return () => window.removeEventListener("sidebar-visibility-change", handleVisibilityChange);
    }, []);

    const togglePin = (agentId: string) => {
        try {
            const hidden = JSON.parse(localStorage.getItem("sidebar_hidden_agents") || "[]") as string[];
            let newHidden;
            if (!hidden.includes(agentId)) {
                // Pin -> Unpin (hide)
                newHidden = [...hidden, agentId];
            } else {
                // Unpin -> Pin (show)
                newHidden = hidden.filter(n => n !== agentId);
            }
            localStorage.setItem("sidebar_hidden_agents", JSON.stringify(newHidden));
            setHiddenAgents(newHidden); // Optimistic update
            window.dispatchEvent(new Event("sidebar-visibility-change"));
        } catch (e) {
            console.error(e);
        }
    };

    const handleCreate = () => {
        setSelectedMaster(undefined);
        setIsDialogOpen(true);
    };

    const handleEdit = (master: MasterPersona) => {
        setSelectedMaster(master);
        setIsDialogOpen(true);
    };

    if (isLoading) {
        return <div className="p-8 text-sm text-muted-foreground">Loading masters...</div>;
    }

    // Separate Presets and Custom
    const presets = masters.filter(m => m.is_preset);
    const customs = masters.filter(m => !m.is_preset);

    const renderMasterItem = (master: MasterPersona) => {
        const isPinned = !hiddenAgents.includes(master.id);
        return (
            <Item key={master.id} className="bg-card hover:bg-muted/50 transition-colors px-4 py-3">
                <ItemMedia>
                    <div className={cn("size-10 rounded-full flex items-center justify-center", master.is_preset ? "bg-primary/10 text-primary" : "bg-purple-500/10 text-purple-500")}>
                        <Bot className="size-6" />
                    </div>
                </ItemMedia>
                <ItemContent className="flex-1 min-w-0">
                    <ItemTitle className="text-base font-medium">{master.name}</ItemTitle>
                    <div className="text-xs text-muted-foreground truncate">{master.description}</div>

                    {master.llm_config?.model_id && (
                        <div className="mt-1 text-xs px-1.5 py-0.5 rounded bg-muted w-fit">
                            {master.llm_config.provider}/{master.llm_config.model_id}
                        </div>
                    )}
                </ItemContent>
                <div className="flex items-center gap-1">
                    <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => togglePin(master.id)}
                        title={isPinned ? t("chat.unpinFromSidebar", "Unpin from Sidebar") : t("chat.pinToSidebar", "Pin to Sidebar")}
                    >
                        {isPinned ? <Pin className="size-4" /> : <PinOff className="size-4 text-muted-foreground" />}
                    </Button>
                    <Button variant="ghost" size="icon" onClick={() => handleEdit(master)}>
                        <Edit2 className="size-4" />
                    </Button>
                    {!master.is_preset && (
                        <AlertDialog>
                            <AlertDialogTrigger asChild>
                                <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive">
                                    <Trash2 className="size-4" />
                                </Button>
                            </AlertDialogTrigger>
                            <AlertDialogContent>
                                <AlertDialogHeader>
                                    <AlertDialogTitle>Delete Master Agent?</AlertDialogTitle>
                                    <AlertDialogDescription>
                                        Are you sure you want to delete "{master.name}"? This action cannot be undone.
                                    </AlertDialogDescription>
                                </AlertDialogHeader>
                                <AlertDialogFooter>
                                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                                    <AlertDialogAction onClick={() => deleteMaster(master.id)}>Delete</AlertDialogAction>
                                </AlertDialogFooter>
                            </AlertDialogContent>
                        </AlertDialog>

                    )}
                </div>
            </Item>
        );
    };

    return (
        <div className="flex flex-col gap-6 p-8 h-full overflow-hidden">
            <div className="flex items-center justify-between">
                <h2 className="text-xl font-bold">Master Agents</h2>
                <Button onClick={handleCreate}>
                    <Plus className="mr-2 size-4" />
                    Create Master
                </Button>
            </div>

            <div className="flex-1 overflow-y-auto pr-2">
                <div className="space-y-6">
                    {customs.length > 0 && (
                        <div>
                            <h3 className="text-sm font-semibold text-muted-foreground mb-2">Custom Agents</h3>
                            <ItemGroup>
                                {customs.map(renderMasterItem)}
                            </ItemGroup>
                        </div>
                    )}

                    <div>
                        <h3 className="text-sm font-semibold text-muted-foreground mb-2">System Presets</h3>
                        <ItemGroup>
                            {presets.map(renderMasterItem)}
                        </ItemGroup>
                    </div>
                </div>
            </div>

            <MasterDialog
                open={isDialogOpen}
                onOpenChange={setIsDialogOpen}
                master={selectedMaster}
            />
        </div>
    );
}
