export type InvestmentStyle = "value" | "growth" | "macro" | "growth_value" | "speculative" | "custom";

export interface MasterPersona {
    id: string;
    name: string;
    name_en?: string;
    avatar: string;
    style: InvestmentStyle;
    description: string;
    tags: string[];
    is_preset: boolean;
    llm_config?: {
        provider?: string;
        model_id?: string;
        parameters?: Record<string, any>;
    };
    system_prompt?: string;
    meta_instruction?: string;
}

export type Stance = "看多" | "看空" | "观望";

export interface DebateMessage {
    agent_id: string;
    agent_name: string;
    content: string;
    stance?: Stance;
    round_number: number;
    timestamp: string;
}

export interface DebateSummary {
    stock_code: string;
    stock_name: string;
    participants: string[];
    consensus_points: string[];
    divergence_points: string[];
    bullish_count: number;
    bearish_count: number;
    neutral_count: number;
    summary_text: string;
}
