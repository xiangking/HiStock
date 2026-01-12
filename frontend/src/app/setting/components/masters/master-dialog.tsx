
import { useForm } from "@tanstack/react-form";
import { User, Sparkles } from "lucide-react"; // Icons for preset/custom
import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { useCreateMaster, useUpdateMaster } from "@/api/boardroom";
import { Button } from "@/components/ui/button";
import {
    Dialog,
    DialogContent,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import {
    Field,
    FieldError,
    FieldGroup,
    FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { MasterPersona } from "@/types/boardroom";
import { ModelConfigForm } from "./model-config-form";

const masterSchema = z.object({
    name: z.string().min(1, "Name is required"),
    description: z.string().min(10, "Description must be at least 10 characters"),
    system_prompt: z.string().optional(),
    meta_instruction: z.string().optional(),
    style: z.string().optional(),
    model_config: z.object({
        provider: z.string().optional(),
        model_id: z.string().optional(),
        parameters: z.record(z.string(), z.any()).optional(),
    }).optional(),
});

interface MasterDialogProps {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    master?: MasterPersona; // If provided, we are in Edit mode
}

export function MasterDialog({ open, onOpenChange, master }: MasterDialogProps) {
    const { t } = useTranslation();
    const { mutate: createMaster, isPending: isCreating } = useCreateMaster();
    const { mutate: updateMaster, isPending: isUpdating } = useUpdateMaster();

    const isEdit = !!master;
    const isPreset = master?.is_preset;
    const [showAdvanced, setShowAdvanced] = useState(false);

    const form = useForm({
        defaultValues: {
            name: master?.name || "",
            description: master?.description || "",
            system_prompt: master?.system_prompt || "",
            meta_instruction: master?.meta_instruction || "",
            style: master?.style || "custom",
            model_config: master?.llm_config || {
                provider: "",
                model_id: "",
                parameters: {}
            },
        },
        validators: {
            onSubmit: masterSchema as any,
        },
        onSubmit: async ({ value }) => {
            const payload = {
                name: value.name,
                description: value.description,
                system_prompt: value.system_prompt || undefined,
                meta_instruction: value.meta_instruction || undefined,
                style: value.style,
                llm_config: value.model_config,
            };

            if (isEdit) {
                // Allow updating any master (backend handles creating override for presets)
                updateMaster({ id: master.id, ...payload });
            } else {
                createMaster(payload);
            }
            onOpenChange(false);
        },
    });

    // Reset form when master changes or dialog opens
    useEffect(() => {
        if (open) {
            form.reset({
                name: master?.name || "",
                description: master?.description || "",
                system_prompt: master?.system_prompt || "",
                meta_instruction: master?.meta_instruction || "",
                style: master?.style || "custom",
                model_config: master?.llm_config || {
                    provider: "",
                    model_id: "",
                    parameters: {}
                },
            });
        }
    }, [open, master, form]);

    const isBusy = isCreating || isUpdating;

    return (
        <Dialog open={open} onOpenChange={onOpenChange}>
            <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
                <form
                    onSubmit={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        form.handleSubmit();
                    }}
                >
                    <DialogHeader>
                        <DialogTitle>
                            {isEdit ? (isPreset ? `Customize Preset: ${master.name}` : "Edit Master") : "Create New Master"}
                        </DialogTitle>
                    </DialogHeader>

                    <div className="flex flex-col gap-6 py-6">
                        {isPreset && (
                            <div className="bg-blue-500/10 text-blue-500 p-3 rounded-md text-sm">
                                customizing System Presets creates a local override. Name and Description initially locked.
                            </div>
                        )}

                        <FieldGroup>
                            <form.Field name="name">
                                {(field) => (
                                    <Field>
                                        <FieldLabel>Name</FieldLabel>
                                        <Input
                                            placeholder="e.g. Warren Buffett"
                                            value={field.state.value}
                                            onChange={(e) => field.handleChange(e.target.value)}
                                            disabled={isPreset}
                                        />
                                        <FieldError errors={field.state.meta.errors} />
                                    </Field>
                                )}
                            </form.Field>

                            <form.Field name="description">
                                {(field) => (
                                    <Field>
                                        <FieldLabel>Description & Persona</FieldLabel>
                                        <Textarea
                                            className="min-h-[80px]"
                                            placeholder="Describe the agent's personality, investment philosophy, and analysis style..."
                                            value={field.state.value}
                                            onChange={(e) => field.handleChange(e.target.value)}
                                            disabled={isPreset}
                                        />
                                        <p className="text-xs text-muted-foreground mt-1">
                                            A general description used to generate the system prompt if not manually specified.
                                        </p>
                                        <FieldError errors={field.state.meta.errors} />
                                    </Field>
                                )}
                            </form.Field>

                            <div className="flex items-center gap-2">
                                <Button
                                    type="button"
                                    variant="ghost"
                                    size="sm"
                                    className="h-8 text-xs"
                                    onClick={() => setShowAdvanced(!showAdvanced)}
                                >
                                    <Sparkles className="size-3 mr-1.5" />
                                    {showAdvanced ? "Hide Advanced Prompting" : "Show Advanced Prompting"}
                                </Button>
                            </div>

                            {showAdvanced && (
                                <div className="space-y-4 border-l-2 pl-4 border-muted">
                                    <form.Field name="system_prompt">
                                        {(field) => (
                                            <Field>
                                                <FieldLabel>System Prompt (Override)</FieldLabel>
                                                <Textarea
                                                    className="min-h-[150px] font-mono text-sm"
                                                    placeholder="Enter explicit system prompt to override generation from description..."
                                                    value={field.state.value}
                                                    onChange={(e) => field.handleChange(e.target.value)}
                                                    disabled={isPreset}
                                                />
                                                <p className="text-xs text-muted-foreground mt-1">
                                                    {isPreset ? "System prompt for preset agents is locked." : "Directly control the LLM instruction. If empty, it will be generated from description."}
                                                </p>
                                            </Field>
                                        )}
                                    </form.Field>

                                    <form.Field name="meta_instruction">
                                        {(field) => (
                                            <Field>
                                                <FieldLabel>Meta Instruction</FieldLabel>
                                                <Textarea
                                                    className="min-h-[80px] font-mono text-sm"
                                                    placeholder="Meta instructions for tool usage and response format..."
                                                    value={field.state.value}
                                                    onChange={(e) => field.handleChange(e.target.value)}
                                                    disabled={isPreset}
                                                />
                                            </Field>
                                        )}
                                    </form.Field>
                                </div>
                            )}


                            {/* Allow model config editing for all agents (since presets can be overridden) */}
                            <ModelConfigForm form={form} />

                        </FieldGroup>
                    </div>

                    <DialogFooter>
                        <Button
                            type="button"
                            variant="outline"
                            onClick={() => onOpenChange(false)}
                        >
                            Cancel
                        </Button>
                        <Button type="submit" disabled={isBusy || !form.state.canSubmit}>
                            {isEdit ? "Save Changes" : "Create Master"}
                        </Button>
                    </DialogFooter>
                </form>
            </DialogContent>
        </Dialog>
    );
}
