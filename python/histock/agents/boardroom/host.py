"""辩论主持人 (Host)

负责控场、推进流程、总结发言。
不发表投资观点，只负责主持。
"""

from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class DebateHost:
    """辩论主持人
    
    职责：
    1. 开场介绍股票和参与嘉宾
    2. 引导辩论流程
    3. 总结辩论结果
    """
    
    def __init__(self, llm_client=None):
        """
        Args:
            llm_client: LLM 客户端，用于生成主持词和总结
        """
        self.llm_client = llm_client
        self.name = "主持人"
    
    def generate_opening(
        self,
        stock_name: str,
        stock_code: str,
        stock_data: str,
        participants: List[str],
        topic: Optional[str] = None,
        factor_analysis: Optional[str] = None,
    ) -> str:
        """生成开场白
        
        Args:
            stock_name: 股票名称
            stock_code: 股票代码
            stock_data: 股票数据（格式化文本）
            participants: 参与者名单
            
        Returns:
            开场白文本
        """
        participants_str = "、".join(participants)
        
        opening = f"""
各位好，欢迎来到大师智投私董会！

今天我们讨论的标的是 **{stock_name} ({stock_code})**。
"""
        
        if topic:
            opening += f"""
今天要探讨的议题是：**{topic}**
"""
        
        if factor_analysis:
            opening += f"""
以下是量化团队提供的因子分析报告，供大家参考：
{factor_analysis}
"""

        topic_instruction = f"围绕“{topic}”这一议题，" if topic else ""
        opening += f"""
{stock_data}

参与今天讨论的嘉宾有：{participants_str}。

接下来，请各位嘉宾根据以上数据，{topic_instruction}依次发表您对这只股票的看法。
请先表明立场（看多/看空/观望），再阐述理由。

现在开始第一轮发言！
""".strip()
        
        return opening
    
    def generate_round_transition(self, round_number: int) -> str:
        """生成轮次过渡语"""
        if round_number == 2:
            return "\n---\n\n好的，第一轮发言完毕。接下来进入第二轮，请各位嘉宾可以针对其他嘉宾的观点进行回应或补充。\n"
        elif round_number == 3:
            return "\n---\n\n第二轮发言完毕。进入最后一轮，请各位做最终陈述。\n"
        else:
            return f"\n---\n\n进入第 {round_number} 轮发言。\n"
    
    async def generate_summary(
        self,
        stock_name: str,
        stock_code: str,
        messages: List[dict],
    ) -> str:
        """生成辩论总结
        
        如果有 LLM 客户端，使用 LLM 生成智能总结；
        否则返回简单的统计总结。
        
        Args:
            stock_name: 股票名称
            stock_code: 股票代码
            messages: 所有辩论消息
            
        Returns:
            总结文本（Markdown 格式）
        """
        # 统计立场
        bullish = 0
        bearish = 0
        neutral = 0
        participants = set()
        
        for msg in messages:
            participants.add(msg.get("agent_name", ""))
            stance = msg.get("stance", "").lower()
            if stance in ["bullish", "看多"]:
                bullish += 1
            elif stance in ["bearish", "看空"]:
                bearish += 1
            else:
                neutral += 1
        
        # 如果有 LLM，生成智能总结
        if self.llm_client:
            summary_text = await self._generate_llm_summary(
                stock_name, stock_code, messages
            )
        else:
            summary_text = self._generate_simple_summary(messages)
        
        # 构建 Markdown 报告
        participants_list = "、".join(participants)
        
        report = f"""
## 📊 私董会辩论总结

### 讨论标的
**{stock_name} ({stock_code})**

### 参与嘉宾
{participants_list}

### 投票结果
- 🟢 看多: {bullish} 票
- 🔴 看空: {bearish} 票  
- ⚪ 观望: {neutral} 票

### 总结
{summary_text}

---
*以上分析仅供参考，不构成任何投资建议。投资有风险，入市需谨慎。*
""".strip()
        
        return report
    
    async def _generate_llm_summary(
        self,
        stock_name: str,
        stock_code: str,
        messages: List[dict],
    ) -> str:
        """使用 LLM 生成智能总结"""
        # 构建对话摘要
        dialog_text = ""
        for msg in messages:
            name = msg.get("agent_name", "未知")
            content = msg.get("content", "")[:500]  # 截取前500字
            stance = msg.get("stance", "")
            stance_label = f"[{stance}]" if stance else ""
            dialog_text += f"\n{name} {stance_label}:\n{content}\n"
        
        prompt = f"""
请为以下股票辩论生成一份简洁的总结报告。

股票: {stock_name} ({stock_code})

辩论记录:
{dialog_text}

请提取：
1. 各方观点的核心论据
2. 主要的共识点（如果有）
3. 主要的分歧点
4. 一句话总结

输出要简洁有力，不要超过300字。
"""
        
        try:
            # Check if llm_client is callable (function) or object with chat method
            if hasattr(self.llm_client, "chat"):
                response = await self.llm_client.chat([
                    {"role": "system", "content": "你是一个专业的财经主持人，擅长总结投资讨论。"},
                    {"role": "user", "content": prompt}
                ])
                content = response.get("content", "")
            elif callable(self.llm_client):
                # Callable (e.g. enhanced_llm_caller)
                # It usually accepts messages and returns content string directly
                messages = [
                    {"role": "system", "content": "你是一个专业的财经主持人，擅长总结投资讨论。"},
                    {"role": "user", "content": prompt}
                ]
                
                # Handling arguments based on signature might be needed, 
                # but standard caller usually takes messages.
                # Assuming EnhancedLLMCaller signature: (messages: list, agent: Optional[MasterAgent] = None) -> str
                try:
                    content = await self.llm_client(messages=messages)
                except TypeError:
                    # Fallback for simple call
                    content = await self.llm_client(messages)
            else:
                logger.warning("DebateHost: llm_client is neither object with .chat() nor callable")
                return self._generate_simple_summary(messages)
                
            return content if content else self._generate_simple_summary(messages)
        except Exception as e:
            logger.warning(f"LLM 总结生成失败: {e}")
            return self._generate_simple_summary(messages)
    
    def _generate_simple_summary(self, messages: List[dict]) -> str:
        """生成简单统计总结"""
        if not messages:
            return "暂无讨论内容。"
        
        viewpoints = []
        for msg in messages:
            name = msg.get("agent_name", "")
            stance = msg.get("stance", "观望")
            if name:
                viewpoints.append(f"{name}倾向{stance}")
        
        return "本次讨论中，" + "，".join(viewpoints) + "。建议投资者综合考虑各方观点后做出决策。"
