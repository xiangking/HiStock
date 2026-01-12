"""大师智能体数据模型"""

from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


class InvestmentStyle(str, Enum):
    """投资风格"""
    VALUE = "value"           # 价值投资
    GROWTH = "growth"         # 成长投资
    MACRO = "macro"           # 宏观投资
    GROWTH_VALUE = "growth_value"  # GARP
    SPECULATIVE = "speculative"    # 投机/短线
    CUSTOM = "custom"         # 用户自定义


@dataclass
class MasterPersona:
    """大师人设配置
    
    定义一个投资大师的所有属性，包括：
    - 基本信息（名称、头像）
    - 投资风格
    - System Prompt（核心性格指令）
    - Meta Instruction（系统强制注入的指令）
    """
    id: str                          # 唯一标识符
    name: str                        # 显示名称
    name_en: Optional[str] = None    # 英文名
    avatar: str = "default"          # 头像标识
    style: InvestmentStyle = InvestmentStyle.CUSTOM
    description: str = ""            # 简短描述
    system_prompt: str = ""          # 核心人设 Prompt
    meta_instruction: str = ""       # 系统强制指令（用户不可修改）
    tags: List[str] = field(default_factory=list)
    is_preset: bool = False          # 是否为预设大师
    created_by: Optional[str] = None # 创建者（UGC 场景）
    model_config: Optional[dict] = None  # 专用模型配置 {provider: str, model_id: str, parameters: dict}
    
    def get_full_system_prompt(self) -> str:
        """获取完整的 System Prompt（包含 Meta Instruction）"""
        meta = f"\n\n【系统指令】{self.meta_instruction}" if self.meta_instruction else ""
        disclaimer = "\n\n【免责声明】以上分析仅供参考，不构成任何投资建议。投资有风险，入市需谨慎。"
        return f"{self.system_prompt}{meta}{disclaimer}"


@dataclass
class MasterAgentData:
    """大师智能体实例
    
    在辩论室中使用的智能体实例，包含人设配置和运行时状态。
    """
    persona: MasterPersona           # 人设配置
    context: str = ""                # 当前上下文（股票数据等）
    conversation_history: List[dict] = field(default_factory=list)
    
    @property
    def id(self) -> str:
        return self.persona.id
    
    @property
    def name(self) -> str:
        return self.persona.name
    
    @property
    def style(self) -> InvestmentStyle:
        return self.persona.style
    
    def build_messages(self, user_message: str) -> List[dict]:
        """构建发送给 LLM 的消息列表"""
        messages = [
            {"role": "system", "content": self.persona.get_full_system_prompt()},
        ]
        
        # 添加上下文（股票数据）
        if self.context:
            messages.append({
                "role": "system", 
                "content": f"【当前讨论的股票数据】\n{self.context}"
            })
        
        # 添加历史对话
        messages.extend(self.conversation_history)
        
        # 添加当前用户消息
        messages.append({"role": "user", "content": user_message})
        
        return messages
    
    def add_to_history(self, role: str, content: str):
        """添加消息到历史记录"""
        self.conversation_history.append({
            "role": role,
            "content": content
        })
    
    def clear_history(self):
        """清空历史记录"""
        self.conversation_history = []
        self.context = ""


@dataclass 
class DebateMessage:
    """辩论消息"""
    agent_id: str                    # 发言者 ID
    agent_name: str                  # 发言者名称
    content: str                     # 发言内容
    stance: Optional[str] = None     # 立场标签: bullish(看多), bearish(看空), neutral(观望)
    round_number: int = 0            # 辩论轮次
    timestamp: Optional[str] = None  # 时间戳
    
    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "content": self.content,
            "stance": self.stance,
            "round": self.round_number,
            "timestamp": self.timestamp,
        }


@dataclass
class DebateChunk:
    """流式辩论内容块"""
    agent_id: str                    # 发言者 ID
    agent_name: str = ""             # 发言者名称
    content: str = ""                # 内容片段
    is_partial: bool = False         # 是否为部分内容
    is_final: bool = False           # 是否为最终消息
    stance: Optional[str] = None     # 立场（仅 is_final=True 时有效）
    full_content: Optional[str] = None  # 完整内容（仅 is_final=True 时有效）
    round_number: int = 0            # 辩论轮次
    timestamp: Optional[str] = None  # 时间戳
    
    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "content": self.content,
            "is_partial": self.is_partial,
            "is_final": self.is_final,
            "stance": self.stance,
            "round": self.round_number,
            "timestamp": self.timestamp,
        }


@dataclass
class DebateSummary:
    """辩论总结报告"""
    stock_code: str
    stock_name: str
    participants: List[str]          # 参与者名单
    consensus_points: List[str]      # 共识点
    divergence_points: List[str]     # 分歧点
    bullish_count: int = 0           # 看多人数
    bearish_count: int = 0           # 看空人数
    neutral_count: int = 0           # 观望人数
    summary_text: str = ""           # 总结文本
    
    def to_markdown(self) -> str:
        """生成 Markdown 格式的总结报告"""
        participants_str = "、".join(self.participants)
        
        consensus = "\n".join(f"- {p}" for p in self.consensus_points) or "- 暂无明确共识"
        divergence = "\n".join(f"- {p}" for p in self.divergence_points) or "- 暂无明显分歧"
        
        return f"""
## 📊 私董会辩论总结

### 讨论标的
**{self.stock_name} ({self.stock_code})**

### 参与嘉宾
{participants_str}

### 投票结果
- 🟢 看多: {self.bullish_count} 票
- 🔴 看空: {self.bearish_count} 票  
- ⚪ 观望: {self.neutral_count} 票

### 共识点
{consensus}

### 分歧点
{divergence}

### 总结
{self.summary_text}

---
*以上分析仅供参考，不构成任何投资建议。*
""".strip()
