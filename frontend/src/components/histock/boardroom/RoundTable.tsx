import { MasterPersona } from "@/types/boardroom";
import { cn } from "@/lib/utils";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { AGENT_AVATAR_MAP } from "@/constants/agent";

interface RoundTableProps {
    participants: MasterPersona[];
    currentSpeakerId?: string;
}

export function RoundTable({ participants, currentSpeakerId }: RoundTableProps) {
    return (
        <div className="w-full bg-secondary/20 rounded-xl p-4">
            <div className="text-center mb-3">
                <h3 className="text-base font-semibold tracking-tight">私董会圆桌</h3>
                <p className="text-xs text-muted-foreground">The Boardroom</p>
            </div>

            <div className="flex flex-wrap justify-center gap-6">
                {participants.map((participant) => {
                    const isSpeaking = participant.id === currentSpeakerId;
                    const avatarSrc = AGENT_AVATAR_MAP[participant.id] || participant.avatar;

                    return (
                        <div
                            key={participant.id}
                            className={cn(
                                "flex flex-col items-center gap-2 transition-all duration-300",
                                isSpeaking ? "scale-110" : "opacity-80 hover:opacity-100"
                            )}
                        >
                            <div className="relative">
                                <Avatar className={cn(
                                    "h-14 w-14 border-2 shadow-sm",
                                    isSpeaking ? "border-primary ring-2 ring-primary/20" : "border-background"
                                )}>
                                    <AvatarImage src={avatarSrc} />
                                    <AvatarFallback className="text-xl font-bold bg-muted text-muted-foreground">
                                        {participant.name.slice(0, 1)}
                                    </AvatarFallback>
                                </Avatar>
                                {isSpeaking && (
                                    <span className="absolute -bottom-1 -right-1 flex h-4 w-4">
                                        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75"></span>
                                        <span className="relative inline-flex rounded-full h-4 w-4 bg-green-500 border-2 border-white"></span>
                                    </span>
                                )}
                            </div>

                            <div className="text-center">
                                <div className={cn(
                                    "font-semibold text-sm",
                                    isSpeaking ? "text-primary" : "text-foreground"
                                )}>
                                    {participant.name}
                                </div>
                                <div className="text-xs text-muted-foreground scale-90">
                                    {participant.style === "value" && "价值投资"}
                                    {participant.style === "growth" && "成长投资"}
                                    {participant.style === "macro" && "宏观对冲"}
                                    {participant.style === "speculative" && "游资/短线"}
                                    {participant.style === "growth_value" && "GARP"}
                                    {participant.style === "custom" && "自定义"}
                                </div>
                            </div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}
