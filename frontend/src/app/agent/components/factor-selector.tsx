import { FC, useState } from "react";
import { useTranslation } from "react-i18next";
import { Check, Loader2, Plus } from "lucide-react";
import { FactorDef, useGetFactors } from "@/api/factor";
import { Button } from "@/components/ui/button";
import {
    Popover,
    PopoverContent,
    PopoverTrigger,
} from "@/components/ui/popover";
import {
    Command,
    CommandEmpty,
    CommandGroup,
    CommandInput,
    CommandItem,
    CommandList,
} from "@/components/ui/command";
import { cn } from "@/lib/utils";
import { toast } from "sonner"; // Use sonner instead of use-toast

interface FactorSelectorProps {
    selectedFactors: FactorDef[];
    onSelect: (factor: FactorDef) => void;
    onRemove: (factorId: string) => void;
}

export const FactorSelector: FC<FactorSelectorProps> = ({
    selectedFactors,
    onSelect,
    onRemove,
}) => {
    const { t } = useTranslation();
    const [open, setOpen] = useState(false);
    const { data: factors = [], isLoading } = useGetFactors();
    // const { toast } = useToast(); // Removed

    const handleSelect = (factor: FactorDef) => {
        const isSelected = selectedFactors.some((f) => f.id === factor.id);
        if (isSelected) {
            onRemove(factor.id);
        } else {
            // Warn if more than 3 factors are selected, but allow it
            if (selectedFactors.length >= 3) {
                toast.warning("Performance Warning", {
                    description: t("agent.factorLimitWarning", "Attaching many factors may increase analysis time."),
                });
            }
            onSelect(factor);
        }
    };

    return (
        <Popover open={open} onOpenChange={setOpen}>
            <PopoverTrigger asChild>
                <Button
                    variant="outline"
                    size="sm"
                    role="combobox"
                    aria-expanded={open}
                    className="gap-2 h-8 rounded-full border-dashed"
                >
                    <Plus className="size-3" />
                    {selectedFactors.length > 0 ? `${selectedFactors.length} Factors` : "Add Factor"}
                </Button>
            </PopoverTrigger>
            <PopoverContent className="w-[300px] p-0" align="start">
                <Command>
                    <CommandInput placeholder="Search factors..." />
                    <CommandList>
                        <CommandEmpty>No factor found.</CommandEmpty>
                        <CommandGroup heading="Technical">
                            {isLoading ? (
                                <div className="py-6 text-center text-sm text-muted-foreground flex justify-center">
                                    <Loader2 className="size-4 animate-spin" />
                                </div>
                            ) : (
                                factors.map((factor) => {
                                    const isSelected = selectedFactors.some(
                                        (f) => f.id === factor.id
                                    );
                                    return (
                                        <CommandItem
                                            key={factor.id}
                                            value={factor.id}
                                            onSelect={() => handleSelect(factor)}
                                        >
                                            <Check
                                                className={cn(
                                                    "mr-2 h-4 w-4",
                                                    isSelected ? "opacity-100" : "opacity-0"
                                                )}
                                            />
                                            <div className="flex flex-col">
                                                <span>{factor.name}</span>
                                                <span className="text-xs text-muted-foreground line-clamp-1">{factor.formula}</span>
                                            </div>
                                        </CommandItem>
                                    );
                                })
                            )}
                        </CommandGroup>
                    </CommandList>
                </Command>
            </PopoverContent>
        </Popover>
    );
};
