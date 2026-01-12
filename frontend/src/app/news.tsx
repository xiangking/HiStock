import CommonAgentArea from "./agent/components/agent-view/common-agent-area";
import NewsFeed from "@/components/histock/news/news-feed";
import { useTranslation } from "react-i18next";
import { useState, useCallback, useRef, useEffect } from "react";

/**
 * News feature page - NewsAgent chat + A-share news feed
 */
export default function NewsFeature() {
    const { t } = useTranslation();
    const [panelWidth, setPanelWidth] = useState(320); // Initial width (w-80 = 320px)
    const isResizing = useRef(false);
    const containerRef = useRef<HTMLDivElement>(null);

    const handleMouseDown = useCallback((e: React.MouseEvent) => {
        e.preventDefault();
        isResizing.current = true;
        document.body.style.cursor = "ew-resize";
        document.body.style.userSelect = "none";
    }, []);

    const handleMouseMove = useCallback((e: MouseEvent) => {
        if (!isResizing.current || !containerRef.current) return;

        const containerRect = containerRef.current.getBoundingClientRect();
        const newWidth = containerRect.right - e.clientX;

        // Constrain width between 250px and 600px
        const clampedWidth = Math.max(250, Math.min(600, newWidth));
        setPanelWidth(clampedWidth);
    }, []);

    const handleMouseUp = useCallback(() => {
        isResizing.current = false;
        document.body.style.cursor = "";
        document.body.style.userSelect = "";
    }, []);

    useEffect(() => {
        document.addEventListener("mousemove", handleMouseMove);
        document.addEventListener("mouseup", handleMouseUp);
        return () => {
            document.removeEventListener("mousemove", handleMouseMove);
            document.removeEventListener("mouseup", handleMouseUp);
        };
    }, [handleMouseMove, handleMouseUp]);

    return (
        <main ref={containerRef} className="relative flex flex-1 overflow-hidden">
            {/* Left: NewsAgent chat with custom title, hide tags and actions */}
            <div className="flex-1 flex flex-col overflow-hidden">
                <CommonAgentArea
                    agentName="NewsAgent"
                    titleOverride={t("news.title")}
                    hideTags
                    hideFactors
                    configPath="/news/config"
                />
            </div>

            {/* Right: News feed sidebar with resizable border */}
            <div
                className="flex-shrink-0 hidden lg:flex overflow-hidden"
                style={{ width: panelWidth }}
            >
                {/* Resize handle */}
                <div
                    onMouseDown={handleMouseDown}
                    className="w-1 hover:w-1 bg-transparent hover:bg-primary/20 cursor-ew-resize transition-colors flex-shrink-0 group"
                >
                    <div className="w-px h-full bg-border group-hover:bg-primary/50 transition-colors" />
                </div>

                {/* News feed content */}
                <div className="flex-1 overflow-hidden">
                    <NewsFeed limit={50} />
                </div>
            </div>
        </main>
    );
}
