import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import {
  useGetStorageSettings,
  useUpdateStorageSettings,
} from "@/api/setting";
import { useFactoryReset } from "@/api/system";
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
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Field,
  FieldContent,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldTitle,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useTauriInfo } from "@/hooks/use-tauri-info";
import { useUpdateToast } from "@/hooks/use-update-toast";
import type { LanguageCode, StockColorMode } from "@/store/settings-store";
import {
  useLanguage,
  useSettingsActions,
  useStockColorMode,
} from "@/store/settings-store";

export default function GeneralPage() {
  const { t } = useTranslation();
  const { theme, setTheme } = useTheme();
  const stockColorMode = useStockColorMode();
  const language = useLanguage();
  const { setStockColorMode, setLanguage } = useSettingsActions();
  const { checkAndUpdate } = useUpdateToast();
  const { isTauriApp, appVersion } = useTauriInfo();
  const { data: storageSettings } = useGetStorageSettings();
  const [dataDir, setDataDir] = useState("");
  const {
    mutateAsync: updateStorageSettings,
    isPending: isSavingStorageSettings,
  } = useUpdateStorageSettings();

  useEffect(() => {
    if (storageSettings?.data_dir) {
      setDataDir(storageSettings.data_dir);
    }
  }, [storageSettings?.data_dir]);

  const { mutate: reset } = useFactoryReset();

  const handleSaveDataDir = async () => {
    const trimmed = dataDir.trim();
    if (!trimmed) return;

    try {
      await updateStorageSettings({ data_dir: trimmed });
      toast.success(
        t(
          "general.storage.saved",
          "Data location saved. Restart HiStock to apply it fully.",
        ),
      );
    } catch (error) {
      toast.error(t("general.storage.error", "Failed to save data location"));
      console.error(error);
    }
  };

  const handleChooseDataDir = async () => {
    try {
      const { open } = await import("@tauri-apps/plugin-dialog");
      const selected = await open({
        directory: true,
        multiple: false,
        title: t("general.storage.title", "Data Location"),
      });
      if (typeof selected === "string") {
        setDataDir(selected);
      }
    } catch (error) {
      toast.error(t("general.storage.chooseError", "Failed to open folder picker"));
      console.error(error);
    }
  };

  return (
    <div className="flex flex-1 flex-col gap-4 p-10">
      <div className="flex flex-col gap-1.5">
        <h1 className="font-bold text-xl">{t("general.title")}</h1>
        <p className="font-normal text-muted-foreground text-sm">
          {t("general.description")}
        </p>
      </div>

      <FieldGroup className="gap-6">
        <Field orientation="horizontal">
          <FieldContent>
            <FieldTitle className="font-medium text-base">
              {t("general.language.title")}
            </FieldTitle>
            <FieldDescription>
              {t("general.language.description")}
            </FieldDescription>
          </FieldContent>
          <Select
            value={language}
            onValueChange={(value) => setLanguage(value as LanguageCode)}
          >
            <SelectTrigger className="w-[280px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="en">
                {t("general.language.options.en")}
              </SelectItem>
              <SelectItem value="zh_CN">
                {t("general.language.options.zh_CN")}
              </SelectItem>
              <SelectItem value="zh_TW">
                {t("general.language.options.zh_TW")}
              </SelectItem>
              <SelectItem value="ja">
                {t("general.language.options.ja")}
              </SelectItem>
            </SelectContent>
          </Select>
        </Field>

        <Field orientation="horizontal">
          <FieldContent>
            <FieldTitle className="font-medium text-base">
              {t("general.theme.title")}
            </FieldTitle>
            <FieldDescription>
              {t("general.theme.description")}
            </FieldDescription>
          </FieldContent>
          <Select
            value={theme ?? "system"}
            onValueChange={(value) => setTheme(value)}
          >
            <SelectTrigger className="w-[280px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="system">
                {t("general.theme.options.system")}
              </SelectItem>
              <SelectItem value="light">
                {t("general.theme.options.light")}
              </SelectItem>
              <SelectItem value="dark">
                {t("general.theme.options.dark")}
              </SelectItem>
            </SelectContent>
          </Select>
        </Field>

        <Field orientation="horizontal">
          <FieldContent>
            <FieldTitle className="font-medium text-base">
              {t("general.quotesColor.title")}
            </FieldTitle>
            <FieldDescription>
              {t("general.quotesColor.description")}
            </FieldDescription>
          </FieldContent>
          <RadioGroup
            className="flex gap-3"
            value={stockColorMode}
            onValueChange={(value) =>
              setStockColorMode(value as StockColorMode)
            }
          >
            <FieldLabel
              className="flex cursor-pointer items-center space-x-3 text-nowrap rounded-lg border border-border p-3"
              htmlFor="green-up"
            >
              <RadioGroupItem value="GREEN_UP_RED_DOWN" id="green-up" />
              {t("general.quotesColor.greenUpRedDown")}
            </FieldLabel>
            <FieldLabel
              className="flex cursor-pointer items-center space-x-3 text-nowrap rounded-lg border border-border p-3"
              htmlFor="red-up"
            >
              <RadioGroupItem value="RED_UP_GREEN_DOWN" id="red-up" />
              {t("general.quotesColor.redUpGreenDown")}
            </FieldLabel>
          </RadioGroup>
        </Field>

        <Field orientation="horizontal">
          <FieldContent>
            <FieldTitle className="font-medium text-base">
              {t("general.storage.title", "Data Location")}
            </FieldTitle>
            <FieldDescription>
              {t(
                "general.storage.description",
                "Choose where local databases, market data, and large runtime files are stored.",
              )}
            </FieldDescription>
            {storageSettings?.default_data_dir && (
              <p className="text-muted-foreground text-xs">
                {t("general.storage.default", "Default")}:{" "}
                <span className="font-mono">
                  {storageSettings.default_data_dir}
                </span>
              </p>
            )}
          </FieldContent>
          <div className="flex w-[420px] items-center gap-2">
            <Input
              value={dataDir}
              onChange={(event) => setDataDir(event.target.value)}
              placeholder={t(
                "general.storage.placeholder",
                "Enter a local folder path",
              )}
              className="font-mono text-xs"
            />
            {isTauriApp && (
              <Button variant="outline" onClick={handleChooseDataDir}>
                {t("general.storage.choose", "Choose")}
              </Button>
            )}
            <Button
              variant="outline"
              onClick={handleSaveDataDir}
              disabled={
                isSavingStorageSettings ||
                !dataDir.trim() ||
                dataDir.trim() === storageSettings?.data_dir
              }
            >
              {isSavingStorageSettings
                ? t("common.saving", "Saving")
                : t("common.save", "Save")}
            </Button>
          </div>
        </Field>

        {isTauriApp && (
          <Field orientation="responsive">
            <FieldTitle className="flex items-center gap-2 font-medium text-base">
              {t("general.updates.title")}
              {appVersion && <Badge variant="secondary">v{appVersion}</Badge>}
            </FieldTitle>
            <Button variant="outline" onClick={checkAndUpdate}>
              {t("general.updates.check")}
            </Button>
          </Field>
        )}
      </FieldGroup>

      {/* Danger Zone */}
      <div className="flex flex-col gap-6 rounded-lg border border-red-200 bg-red-50 p-6 dark:border-red-900/50 dark:bg-red-950/20">
        <div className="flex flex-col gap-1.5">
          <h2 className="font-semibold text-lg text-red-600 dark:text-red-400">
            {t("general.danger.title", "Danger Zone")}
          </h2>
          <p className="text-red-600/80 text-sm dark:text-red-400/80">
            {t(
              "general.danger.description",
              "Destructive actions that cannot be undone.",
            )}
          </p>
        </div>

        <Field orientation="horizontal">
          <FieldContent>
            <FieldTitle className="font-medium text-base">
              {t("general.reset.title", "Factory Reset")}
            </FieldTitle>
            <FieldDescription>
              {t(
                "general.reset.description",
                "Clear all data and reset system to initial state.",
              )}
            </FieldDescription>
          </FieldContent>
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button variant="destructive">
                {t("general.reset.button", "Restore Default Settings")}
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>
                  {t("general.reset.confirmTitle", "Are you absolutely sure?")}
                </AlertDialogTitle>
                <AlertDialogDescription>
                  {t(
                    "general.reset.confirmDesc",
                    "This action cannot be undone. This will permanently delete your chat history, custom agents, and API key configurations.",
                  )}
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>
                  {t("common.cancel", "Cancel")}
                </AlertDialogCancel>
                <AlertDialogAction
                  className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                  onClick={() => reset()}
                >
                  {t("common.confirm", "Confirm")}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </Field>
      </div>
    </div>
  );
}
