import { AlertCircle, ExternalLink, Info, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import {
  useGetDataSources,
  useGetStorageSettings,
  useUpdateDataSource,
  useUpdateStorageSettings,
} from "@/api/setting";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import type { DataSourceInfo } from "@/types/setting";

function useLocalizedSource(source: DataSourceInfo) {
  const { t } = useTranslation();
  const prefix = `settings.dataSources.sources.${source.id}`;

  return {
    name: t(`${prefix}.name`, source.name),
    description: t(`${prefix}.description`, source.description),
    freeTier: t(`${prefix}.freeTier`, source.free_tier),
    dataTypes: source.data_types.map((dataType) =>
      t(`${prefix}.dataTypes.${dataType}`, dataType),
    ),
    limitations: source.limitations.map((limitation, index) =>
      t(`${prefix}.limitations.${index}`, limitation),
    ),
  };
}

function DataSourceCard({
  source,
  disabled,
  onStartupChange,
}: {
  source: DataSourceInfo;
  disabled: boolean;
  onStartupChange: (checked: boolean) => void;
}) {
  const { t } = useTranslation();
  const localized = useLocalizedSource(source);

  return (
    <Card className="rounded-lg shadow-none">
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle className="text-base">{localized.name}</CardTitle>
          <Badge variant="secondary">{localized.freeTier}</Badge>
          {!source.requires_api_key && (
            <Badge variant="outline">
              {t("settings.dataSources.noApiKey", "No API key")}
            </Badge>
          )}
          {!source.implemented && (
            <Badge variant="outline">
              {t("settings.dataSources.planned", "Planned")}
            </Badge>
          )}
        </div>
        <CardDescription>{localized.description}</CardDescription>
        <CardAction>
          <div className="flex items-center gap-3">
            <span className="text-muted-foreground text-sm">
              {t("settings.dataSources.startupEnabled", "Start on launch")}
            </span>
            <Switch
              checked={source.startup_enabled}
              disabled={disabled}
              onCheckedChange={onStartupChange}
            />
          </div>
        </CardAction>
      </CardHeader>

      <CardContent className="flex flex-col gap-4">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="flex flex-col gap-2">
            <p className="font-medium text-sm">
              {t("settings.dataSources.markets", "Markets")}
            </p>
            <div className="flex flex-wrap gap-2">
              {source.markets.map((market) => (
                <Badge key={market} variant="outline">
                  {market}
                </Badge>
              ))}
            </div>
          </div>

          <div className="flex flex-col gap-2">
            <p className="font-medium text-sm">
              {t("settings.dataSources.dataTypes", "Data")}
            </p>
            <div className="flex flex-wrap gap-2">
              {localized.dataTypes.map((dataType) => (
                <Badge key={dataType} variant="outline">
                  {dataType}
                </Badge>
              ))}
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-2">
          <p className="font-medium text-sm">
            {t("settings.dataSources.limitations", "Notes")}
          </p>
          <ul className="flex flex-col gap-1 text-muted-foreground text-sm">
            {localized.limitations.map((limitation) => (
              <li key={limitation} className="flex gap-2">
                <AlertCircle className="mt-0.5 size-3.5 shrink-0" />
                <span>{limitation}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex items-center justify-between border-t pt-4">
          <div className="flex items-center gap-2 text-muted-foreground text-xs">
            <RotateCcw className="size-3.5" />
            <span>
              {source.startup_enabled === source.default_startup_enabled
                ? t(
                    "settings.dataSources.defaultState",
                    "Using default startup state",
                  )
                : t(
                    "settings.dataSources.customState",
                    "Custom startup state saved",
                  )}
            </span>
          </div>

          <Button variant="outline" size="sm" asChild>
            <a href={source.docs_url} target="_blank" rel="noreferrer">
              <ExternalLink className="size-4" />
              {t("settings.dataSources.docs", "Docs")}
            </a>
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function StorageLocationCard() {
  const { t } = useTranslation();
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

  return (
    <Card className="rounded-lg shadow-none">
      <CardHeader>
        <CardTitle className="text-base">
          {t("general.storage.title", "Data Location")}
        </CardTitle>
        <CardDescription>
          {t(
            "general.storage.description",
            "Choose where local databases, market data, and large runtime files are stored.",
          )}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex items-center gap-2">
          <Input
            value={dataDir}
            onChange={(event) => setDataDir(event.target.value)}
            placeholder={t(
              "general.storage.placeholder",
              "Enter a local folder path",
            )}
            className="font-mono text-xs"
          />
          <Button variant="outline" onClick={handleChooseDataDir}>
            {t("general.storage.choose", "Choose")}
          </Button>
          <Button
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
        {storageSettings?.default_data_dir && (
          <p className="text-muted-foreground text-xs">
            {t("general.storage.default", "Default")}:{" "}
            <span className="font-mono">{storageSettings.default_data_dir}</span>
          </p>
        )}
      </CardContent>
    </Card>
  );
}

export default function DataSourcesSettingPage() {
  const { t } = useTranslation();
  const { data: sources = [], isLoading } = useGetDataSources();
  const { mutate: updateDataSource, isPending } = useUpdateDataSource();

  return (
    <div className="scroll-container flex flex-1 flex-col gap-6 p-10">
      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-col gap-1.5">
          <h1 className="font-bold text-xl">
            {t("settings.dataSources.title", "Data Sources")}
          </h1>
          <p className="max-w-3xl font-normal text-muted-foreground text-sm">
            {t(
              "settings.dataSources.description",
              "Manage free market data sources used by the local desktop backend. Startup changes apply the next time the backend starts.",
            )}
          </p>
        </div>
      </div>

      <Alert className="bg-muted/40">
        <Info />
        <AlertTitle>
          {t("settings.dataSources.noticeTitle", "Free-source strategy")}
        </AlertTitle>
        <AlertDescription>
          {t(
            "settings.dataSources.noticeDescription",
            "Free sources are useful for personal research, but upstream websites and free APIs can be slow, limited, or temporarily unavailable. HiStock uses local caching and fallback routing to reduce stalls.",
          )}
        </AlertDescription>
      </Alert>

      <StorageLocationCard />

      {isLoading ? (
        <div className="text-muted-foreground text-sm">
          {t("common.loading")}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          {sources.map((source) => (
            <DataSourceCard
              key={source.id}
              source={source}
              disabled={!source.implemented || isPending}
              onStartupChange={(checked) =>
                updateDataSource({
                  source_id: source.id,
                  startup_enabled: checked,
                })
              }
            />
          ))}
        </div>
      )}
    </div>
  );
}
