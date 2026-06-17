import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";

import { useGetModelProviderDetail, useGetModelProviders } from "@/api/setting";
import {
    AlertDialog,
    AlertDialogAction,
    AlertDialogCancel,
    AlertDialogContent,
    AlertDialogDescription,
    AlertDialogFooter,
    AlertDialogHeader,
    AlertDialogTitle,
} from "@/components/ui/alert-dialog";

export const ApiKeyCheck = () => {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const [open, setOpen] = useState(false);

    const { data: providers = [], isLoading: isLoadingProviders } =
        useGetModelProviders();
    const defaultProvider = providers[0]?.provider;
    const { data: providerDetail, isLoading: isLoadingDetail } =
        useGetModelProviderDetail(defaultProvider);
    const isLoading = isLoadingProviders || isLoadingDetail;

    useEffect(() => {
        if (isLoading) return;

        // Check if we have already dismissed this warning in this session
        const dismissed = sessionStorage.getItem("histock-apikey-check-dismissed");
        if (dismissed) return;

        // If no keys configured, show alert
        if (!providerDetail?.api_key) {
            setOpen(true);
        }
    }, [isLoading, providerDetail?.api_key]);

    const handleConfigure = () => {
        setOpen(false);
        navigate("/setting");
    };

    const handleLater = () => {
        setOpen(false);
        sessionStorage.setItem("histock-apikey-check-dismissed", "true");
    };

    return (
        <AlertDialog open={open} onOpenChange={setOpen}>
            <AlertDialogContent>
                <AlertDialogHeader>
                    <AlertDialogTitle>{t("general.apiKeyCheck.title")}</AlertDialogTitle>
                    <AlertDialogDescription>
                        {t("general.apiKeyCheck.description")}
                    </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                    <AlertDialogCancel onClick={handleLater}>
                        {t("general.apiKeyCheck.later")}
                    </AlertDialogCancel>
                    <AlertDialogAction onClick={handleConfigure}>
                        {t("general.apiKeyCheck.configure")}
                    </AlertDialogAction>
                </AlertDialogFooter>
            </AlertDialogContent>
        </AlertDialog>
    );
};
