import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";

import { useGetSortedModelProviders } from "@/api/setting";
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

    // @ts-ignore - we added hasAnyKey to the hook return
    const { hasAnyKey, isLoading } = useGetSortedModelProviders();

    useEffect(() => {
        if (isLoading) return;

        // Check if we have already dismissed this warning in this session
        const dismissed = sessionStorage.getItem("histock-apikey-check-dismissed");
        if (dismissed) return;

        // If no keys configured, show alert
        if (!hasAnyKey) {
            setOpen(true);
        }
    }, [isLoading, hasAnyKey]);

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
