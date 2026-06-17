import { DebateMessage, Stance } from "@/types/boardroom";
import { cn } from "@/lib/utils";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { AGENT_AVATAR_MAP } from "@/constants/agent";

interface ChatStreamProps {
    messages: DebateMessage[];
}

function getStanceColor(stance?: Stance) {
    switch (stance) {
        case "看多":
            return "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400 hover:bg-green-100 dark:hover:bg-green-900/30";
        case "看空":
            return "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400 hover:bg-red-100 dark:hover:bg-red-900/30";
        case "观望":
            return "bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800";
        default:
            return "bg-secondary text-secondary-foreground hover:bg-secondary";
    }
}

function getInitials(name?: string) {
    if (!name) return "?";
    return name.slice(0, 1).toUpperCase();
}

export function ChatStream({ messages }: ChatStreamProps) {
    return (
        <div className="flex flex-col space-y-6 p-4">
            {messages.map((msg, index) => {
                const isHost = msg.agent_id === "host";
                const messageKey = msg.timestamp
                    ? `${msg.agent_id}-${msg.round_number}-${msg.timestamp}`
                    : `${msg.agent_id}-${msg.round_number}-${index}`;

                return (
                    <div
                        key={messageKey}
                        className={cn(
                            "flex w-full max-w-3xl gap-4",
                            isHost ? "mx-auto justify-center" : ""
                        )}
                    >
                        {!isHost && (
                            <Avatar className="h-10 w-10 border shadow-sm">
                                <AvatarImage src={AGENT_AVATAR_MAP[msg.agent_id]} />
                                <AvatarFallback>{getInitials(msg.agent_name)}</AvatarFallback>
                            </Avatar>
                        )}

                        <div
                            className={cn(
                                "flex flex-col gap-2",
                                isHost ? "w-full items-center text-center" : "flex-1"
                            )}
                        >
                            <div className="flex items-center gap-2">
                                <span className="font-semibold text-sm">
                                    {msg.agent_name}
                                </span>
                                {msg.stance && (
                                    <Badge variant="secondary" className={getStanceColor(msg.stance)}>
                                        {msg.stance}
                                    </Badge>
                                )}
                                {msg.round_number > 0 && !isHost && (
                                    <span className="text-muted-foreground text-xs">
                                        第 {msg.round_number} 轮
                                    </span>
                                )}
                            </div>

                            <div
                                className={cn(
                                    "rounded-lg p-4 text-sm leading-relaxed shadow-sm",
                                    isHost
                                        ? "w-full bg-secondary/50 py-2 text-secondary-foreground"
                                        : "border bg-card text-card-foreground"
                                )}
                            >
                                <div className="prose dark:prose-invert max-w-none break-words text-sm">
                                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                        {msg.content}
                                    </ReactMarkdown>
                                </div>
                            </div>

                            <span className="ml-1 text-[10px] text-muted-foreground">
                                {new Date(msg.timestamp).toLocaleTimeString()}
                            </span>
                        </div>
                    </div>
                );
            })}
        </div>
    );
}
