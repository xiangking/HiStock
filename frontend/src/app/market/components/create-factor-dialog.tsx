import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useCreateFactor } from "@/api/factor";
import { Button } from "@/components/ui/button";
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
    DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Plus, Loader2 } from "lucide-react";
import { toast } from "sonner";

export function CreateFactorDialog() {
    const { t } = useTranslation();
    const [open, setOpen] = useState(false);
    const [name, setName] = useState("");
    const [formula, setFormula] = useState("");
    const [description, setDescription] = useState("");

    const { mutate: createFactor, isPending } = useCreateFactor();

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        if (!name || !formula) {
            toast.error(t("factorMarket.errorNameAndFormula"));
            return;
        }

        createFactor({ name, formula, category: "Custom", description }, {
            onSuccess: () => {
                toast.success(t("factorMarket.createSuccess"));
                setOpen(false);
                resetForm();
            },
            onError: (error: any) => {
                toast.error(error.message || t("common.failed")); // Use common failed if exists
            }
        });
    };

    const resetForm = () => {
        setName("");
        setFormula("");
        setDescription("");
    };

    return (
        <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
                <Button className="gap-2">
                    <Plus className="size-4" />
                    {t("factorMarket.newFactor")}
                </Button>
            </DialogTrigger>
            <DialogContent className="sm:max-w-[525px]">
                <form onSubmit={handleSubmit}>
                    <DialogHeader>
                        <DialogTitle>{t("factorMarket.createTitle")}</DialogTitle>
                        <DialogDescription>
                            {t("factorMarket.createDesc")}
                        </DialogDescription>
                    </DialogHeader>
                    <div className="grid gap-4 py-4">
                        <div className="grid grid-cols-4 items-center gap-4">
                            <Label htmlFor="name" className="text-right">{t("factorMarket.name")}</Label>
                            <Input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. My Factor" className="col-span-3" />
                        </div>
                        <div className="grid grid-cols-4 items-start gap-4">
                            <Label htmlFor="formula" className="text-right mt-2">{t("factorMarket.formula")}</Label>
                            <div className="col-span-3 space-y-2">
                                <Textarea
                                    id="formula"
                                    value={formula}
                                    onChange={(e) => setFormula(e.target.value)}
                                    placeholder="e.g. CLOSE > MA(CLOSE, 30)"
                                    className="font-mono text-xs min-h-[100px]"
                                />
                                <div className="bg-muted/50 p-3 rounded-md text-[10px] space-y-2">
                                    <p className="font-semibold text-muted-foreground uppercase tracking-wider">{t("factorMarket.references")}</p>
                                    <div className="grid grid-cols-2 gap-2">
                                        <div>
                                            <p className="font-bold text-primary">{t("factorMarket.variables")}:</p>
                                            <p>OPEN, HIGH, LOW, CLOSE, VOLUME</p>
                                        </div>
                                        <div>
                                            <p className="font-bold text-primary">{t("factorMarket.functions")}:</p>
                                            <p>MA(s, t), RSI(s, t), MACD(s), CROSS(a, b)</p>
                                        </div>
                                    </div>
                                    <p className="italic text-muted-foreground mt-1 text-[9px]">{t("factorMarket.note")}</p>
                                </div>
                            </div>
                        </div>
                        <div className="grid grid-cols-4 items-center gap-4">
                            <Label htmlFor="description" className="text-right">{t("factorMarket.descriptionLabel")}</Label>
                            <Textarea id="description" value={description} onChange={(e) => setDescription(e.target.value)} className="col-span-3 h-20" />
                        </div>
                    </div>
                    <DialogFooter>
                        <Button type="submit" disabled={isPending} className="w-full sm:w-auto">
                            {isPending && <Loader2 className="mr-2 size-4 animate-spin" />}
                            {t("factorMarket.createButton")}
                        </Button>
                    </DialogFooter>
                </form>
            </DialogContent>
        </Dialog>
    );
}
