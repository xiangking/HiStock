"""多智能体辩论室 (The Boardroom)

实现多智能体星型拓扑辩论：Host + N Advisors
支持 Round Robin 轮询辩论模式。
"""

import asyncio
from loguru import logger
import re
from datetime import datetime
from typing import AsyncGenerator, Callable, Dict, List, Optional, Any

from ..masters.factory import get_master_factory, MasterAgentFactory
from ..masters.models import MasterAgentData, DebateMessage, DebateSummary, DebateChunk
from .host import DebateHost



# 默认辩论轮数
DEFAULT_ROUNDS = 2


class DebateRoom:
    """多智能体辩论室
    
    核心流程：
    1. 初始化：用户选择 N 个 Agent，输入股票代码
    2. 数据获取：调用 AkShare 获取股票数据
    3. 主持人开场
    4. 轮询辩论 (Round Robin)
    5. 主持人总结
    
    使用示例:
        room = DebateRoom(
            llm_caller=my_llm_caller,  # 异步 LLM 调用函数
        )
        
        # 启动辩论
        async for message in room.start_debate(
            stock_code="600519",
            master_ids=["warren_buffett", "cathie_wood"],
            rounds=2,
        ):
            print(f"{message.agent_name}: {message.content}")
    """
    
    def __init__(
        self,
        llm_caller: Optional[Callable] = None,
        factory: Optional[MasterAgentFactory] = None,
        use_super_agent: bool = True,
    ):
        """
        Args:
            llm_caller: 异步 LLM 调用函数，签名为:
                async def llm_caller(messages: List[dict]) -> str
            factory: 大师工厂实例，默认使用全局工厂
            use_super_agent: 是否使用 SuperAgent 获取智能响应（默认启用）
        """
        self.llm_caller = llm_caller
        self.factory = factory or get_master_factory()
        self.host = DebateHost(llm_client=self if llm_caller else None)
        self.use_super_agent = use_super_agent
        
        # 辩论状态
        self.agents: List[MasterAgentData] = []
        self.messages: List[DebateMessage] = []
        self.stock_info: Dict[str, Any] = {}
        self.is_running: bool = False
        self.debate_id: Optional[str] = None  # 每次辩论的唯一标识
        self.topic: Optional[str] = None  # 本次辩论议题
        self._super_agent_adapter: Optional[Any] = None  # Lazy initialized
    
    async def start_debate(
        self,
        stock_code: str,
        master_ids: List[str],
        rounds: int = DEFAULT_ROUNDS,
        topic: Optional[str] = None,
        factors: List[str] = None,
    ) -> AsyncGenerator[DebateMessage, None]:
        """启动辩论（流式输出）
        
        Args:
            stock_code: 股票代码
            master_ids: 参与辩论的大师 ID 列表（2-4 人最佳）
            rounds: 辩论轮数
            
        Yields:
            DebateMessage 辩论消息
        """
        if factors is None:
            factors = []

        if self.is_running:
            raise RuntimeError("辩论已在进行中")
        
        if len(master_ids) < 2:
            raise ValueError("至少需要 2 位大师参与辩论")
        
        self.is_running = True
        self.messages = []
        
        # Generate unique debate_id and initialize SuperAgent adapter
        import uuid
        self.debate_id = str(uuid.uuid4())[:8]
        self.topic = topic
        logger.info(f"DebateRoom: Starting debate {self.debate_id} with topic='{topic}', factors={factors}")
        
        if self.use_super_agent:
            try:
                from .super_agent_adapter import BoardroomSuperAgentAdapter
                self._super_agent_adapter = BoardroomSuperAgentAdapter(self.debate_id)
                logger.info(f"DebateRoom: Initialized SuperAgent adapter for debate {self.debate_id}")
            except Exception as e:
                logger.warning(f"DebateRoom: Failed to init SuperAgent adapter: {e}, falling back to simple LLM")
                self._super_agent_adapter = None
        
        try:
            # 1. 获取股票数据
            stock_data_text = await self._fetch_stock_data(stock_code)
            
            # 1.5. 因子分析 (如果选择了因子)
            factor_analysis_text = None
            if factors:
                try:
                    from histock.agents.quantitative_agent.tools import evaluate_multiple_factors
                    import asyncio
                    import functools

                    logger.info(f"Running direct factor analysis for {stock_code} with factors: {factors}")
                    
                    # Run tool in executor to avoid blocking event loop
                    loop = asyncio.get_running_loop()
                    results = await loop.run_in_executor(
                        None, 
                        functools.partial(evaluate_multiple_factors, stock_code, factors)
                    )
                    
                    # Format results to Markdown
                    factor_analysis_text = f"## 量化因子分析报告 ({stock_code})\n\n"
                    factor_analysis_text += f"**通过率**: {results.get('pass_rate', '0%')} ({results.get('triggered_count', 0)}/{results.get('total_factors', 0)})\n\n"
                    factor_analysis_text += "| 因子名称 | 触发状态 | 当前值 | 说明 |\n"
                    factor_analysis_text += "| :--- | :---: | :--- | :--- |\n"
                    
                    for item in results.get("factors", []):
                        status = "✅ 是" if item.get("is_triggered") else "❌ 否"
                        val = str(item.get("value", "N/A"))
                        # Truncate value if too long
                        if len(val) > 20: val = val[:20] + "..."
                        desc = item.get("description", "")
                        # 翻译因子名称（如果需要，或者保持原样，因为 system factors 可能是英文 ID 或者是中文 Name，Name 一般是中文）
                        # 假设 item.get('factor') 返回的是 name。tools.evaluate_factor 返回的是 name。
                        # tools.py 里 name = system_factor.name，而 SYSTEM_FACTORS 定义里 name 通常是中文吗？
                        # 检查一下 SYSTEM_FACTORS 的定义比较稳妥，但在 tools.py 里没有显式定义。
                        # 不过从之前用户的截图或上下文看，Factor Name 是中文的（如"低PE", "高ROE"）。
                        factor_analysis_text += f"| {item.get('factor')} | {status} | {val} | {desc} |\n"
                    
                    logger.info("Factor analysis completed successfully via direct tool call")
                except Exception as e:
                    logger.error(f"Factor analysis failed: {e}")
                    factor_analysis_text = f"[因子分析生成失败: {e}]"

            # 2. 创建智能体实例
            self.agents = self.factory.create_agents(master_ids, stock_data_text)
            if len(self.agents) < 2:
                raise ValueError("无法创建足够的智能体")
            
            participant_names = [a.name for a in self.agents]
            
            # 3. 主持人开场
            opening = self.host.generate_opening(
                stock_name=self.stock_info.get("name", "未知"),
                stock_code=stock_code,
                stock_data=stock_data_text,
                participants=participant_names,
                topic=self.topic,
                factor_analysis=factor_analysis_text,
            )
            
            opening_msg = DebateMessage(
                agent_id="host",
                agent_name="主持人",
                content=opening,
                stance=None,
                round_number=0,
                timestamp=datetime.now().isoformat(),
            )
            self.messages.append(opening_msg)
            yield opening_msg
            
            # 4. 多轮辩论
            for round_num in range(1, rounds + 1):
                if round_num > 1:
                    # 轮次过渡
                    transition = self.host.generate_round_transition(round_num)
                    transition_msg = DebateMessage(
                        agent_id="host",
                        agent_name="主持人",
                        content=transition,
                        stance=None,
                        round_number=round_num,
                        timestamp=datetime.now().isoformat(),
                    )
                    self.messages.append(transition_msg)
                    yield transition_msg
                
                # 轮询每个智能体
                for agent in self.agents:
                    message = await self._agent_speak(agent, round_num)
                    self.messages.append(message)
                    yield message
                    
                    # 将发言添加到其他智能体的上下文
                    self._broadcast_message(agent.id, message)
            
            # 5. 主持人总结
            summary = await self.host.generate_summary(
                stock_name=self.stock_info.get("name", "未知"),
                stock_code=stock_code,
                messages=[m.to_dict() for m in self.messages if m.agent_id != "host"],
            )
            
            summary_msg = DebateMessage(
                agent_id="host",
                agent_name="主持人",
                content=summary,
                stance=None,
                round_number=rounds + 1,
                timestamp=datetime.now().isoformat(),
            )
            self.messages.append(summary_msg)
            yield summary_msg
            
        finally:
            self.is_running = False
    
    async def start_debate_streaming(
        self,
        stock_code: str,
        master_ids: List[str],
        rounds: int = DEFAULT_ROUNDS,
        topic: Optional[str] = None,
        factors: List[str] = None,
    ) -> AsyncGenerator[DebateChunk, None]:
        """启动辩论（流式输出版本）
        
        Args:
            stock_code: 股票代码或名称
            master_ids: 参与辩论的大师 ID 列表
            rounds: 辩论轮数
            topic: 讨论议题
            factors: 量化因子列表
            
        Yields:
            DebateChunk: 流式内容块
        """
        if factors is None:
            factors = []

        if self.is_running:
            raise RuntimeError("辩论已在进行中")
        
        if len(master_ids) < 2:
            raise ValueError("至少需要 2 位大师参与辩论")
        
        self.is_running = True
        self.messages = []
        
        import uuid
        self.debate_id = str(uuid.uuid4())[:8]
        self.topic = topic
        logger.info(f"DebateRoom: Starting streaming debate {self.debate_id}")
        
        if self.use_super_agent:
            try:
                from .super_agent_adapter import BoardroomSuperAgentAdapter
                self._super_agent_adapter = BoardroomSuperAgentAdapter(self.debate_id)
            except Exception as e:
                logger.warning(f"Failed to init adapter: {e}")
                self._super_agent_adapter = None
        
        try:
            # 1. 获取股票数据
            stock_data_text = await self._fetch_stock_data(stock_code)
            
            # 2. 创建智能体实例
            self.agents = self.factory.create_agents(master_ids, stock_data_text)
            if len(self.agents) < 2:
                raise ValueError("无法创建足够的智能体")
            
            participant_names = [a.name for a in self.agents]
            
            # 3. 主持人开场 (as complete chunk)
            opening = self.host.generate_opening(
                stock_name=self.stock_info.get("name", "未知"),
                stock_code=stock_code,
                stock_data=stock_data_text,
                participants=participant_names,
                topic=self.topic,
            )
            
            opening_msg = DebateMessage(
                agent_id="host",
                agent_name="主持人",
                content=opening,
                stance=None,
                round_number=0,
                timestamp=datetime.now().isoformat(),
            )
            self.messages.append(opening_msg)
            
            # Yield opening as a complete chunk
            yield DebateChunk(
                agent_id="host",
                agent_name="主持人",
                content=opening,
                is_partial=False,
                is_final=True,
                stance=None,
                full_content=opening,
                round_number=0,
                timestamp=datetime.now().isoformat(),
            )
            
            # 4. 多轮辩论
            for round_num in range(1, rounds + 1):
                if round_num > 1:
                    transition = self.host.generate_round_transition(round_num)
                    yield DebateChunk(
                        agent_id="host",
                        agent_name="主持人",
                        content=transition,
                        is_partial=False,
                        is_final=True,
                        round_number=round_num,
                        timestamp=datetime.now().isoformat(),
                    )
                
                # 轮询每个智能体 (streaming)
                for agent in self.agents:
                    async for chunk in self._agent_speak_streaming(agent, round_num):
                        yield chunk
            
            # 5. 主持人总结
            summary = await self.host.generate_summary(
                stock_name=self.stock_info.get("name", "未知"),
                stock_code=stock_code,
                messages=[m.to_dict() for m in self.messages if m.agent_id != "host"],
            )
            
            yield DebateChunk(
                agent_id="host",
                agent_name="主持人",
                content=summary,
                is_partial=False,
                is_final=True,
                round_number=rounds + 1,
                timestamp=datetime.now().isoformat(),
            )
            
        finally:
            self.is_running = False
    
    async def _fetch_stock_data(self, stock_code: str) -> str:
        """获取股票数据
        
        尝试从 AkShare 获取，失败则进入降级模式。
        """
        try:
            from ...tools.ashare_toolkit import AShareToolkit
            
            toolkit = AShareToolkit()
            self.stock_info = await toolkit.get_stock_info(stock_code)
            return toolkit.format_for_prompt(self.stock_info)
            
        except Exception as e:
            logger.warning(f"获取股票数据失败，进入降级模式: {e}")
            self.stock_info = {"name": f"股票{stock_code}", "code": stock_code}
            return f"""
【{stock_code} 数据获取失败】
由于行情数据暂时不可用，请各位嘉宾基于公开信息和一般性商业逻辑进行分析。
建议讨论该股票的：
- 所属行业和竞争格局
- 基本商业模式
- 潜在风险和机会
""".strip()
    
    async def _agent_speak(
        self, 
        agent: MasterAgentData, 
        round_num: int
    ) -> DebateMessage:
        """让智能体发言"""
        # 构建发言提示
        if round_num == 1:
            if self.topic:
                prompt = f"请结合股票数据，重点围绕议题【{self.topic}】发表你的看法。先表明立场（看多/看空/观望），再深入阐述理由。"
            else:
                prompt = "请根据以上股票数据，发表你对这只股票的看法。先表明立场（看多/看空/观望），再阐述理由。"
        else:
            # 后续轮次可以回应其他嘉宾
            if self.topic:
                prompt = f"请针对其他嘉宾围绕议题【{self.topic}】的观点，补充或反驳你的看法。可以先点评别人的观点，再重申或调整你的立场。"
            else:
                prompt = "请针对其他嘉宾的观点，补充或反驳你的看法。可以先点评别人的观点，再重申或调整你的立场。"
        
        # 调用 LLM
        content = await self._call_llm(agent, prompt)
        
        # 提取立场标签
        stance = self._extract_stance(content)
        
        message = DebateMessage(
            agent_id=agent.id,
            agent_name=agent.name,
            content=content,
            stance=stance,
            round_number=round_num,
            timestamp=datetime.now().isoformat(),
        )
        
        # 记录到该智能体的历史
        agent.add_to_history("assistant", content)
        
        return message
    
    async def _agent_speak_streaming(
        self, 
        agent: MasterAgentData, 
        round_num: int
    ) -> AsyncGenerator[DebateChunk, None]:
        """让智能体发言（流式输出版本）
        
        Yields:
            DebateChunk: 流式内容块，包括 partial 和 final 两种类型
        """
        # 构建发言提示
        if round_num == 1:
            if self.topic:
                prompt = f"请结合股票数据，重点围绕议题【{self.topic}】发表你的看法。先表明立场（看多/看空/观望），再深入阐述理由。"
            else:
                prompt = "请根据以上股票数据，发表你对这只股票的看法。先表明立场（看多/看空/观望），再阐述理由。"
        else:
            if self.topic:
                prompt = f"请针对其他嘉宾围绕议题【{self.topic}】的观点，补充或反驳你的看法。可以先点评别人的观点，再重申或调整你的立场。"
            else:
                prompt = "请针对其他嘉宾的观点，补充或反驳你的看法。可以先点评别人的观点，再重申或调整你的立场。"
        
        # 使用流式 LLM 调用
        full_content = ""
        
        if self._super_agent_adapter:
            try:
                async for chunk in self._super_agent_adapter.generate_response_stream(
                    agent=agent,
                    user_message=prompt,
                    conversation_history=agent.conversation_history,
                    debate_messages=self.messages,
                    topic=self.topic,
                ):
                    full_content += chunk
                    yield DebateChunk(
                        agent_id=agent.id,
                        agent_name=agent.name,
                        content=chunk,
                        is_partial=True,
                        round_number=round_num,
                        timestamp=datetime.now().isoformat(),
                    )
            except Exception as e:
                logger.warning(f"流式调用失败: {e}")
                # Fallback to non-streaming
                full_content = await self._call_llm(agent, prompt)
                yield DebateChunk(
                    agent_id=agent.id,
                    agent_name=agent.name,
                    content=full_content,
                    is_partial=True,
                    round_number=round_num,
                )
        else:
            # Fallback to non-streaming
            full_content = await self._call_llm(agent, prompt)
            yield DebateChunk(
                agent_id=agent.id,
                agent_name=agent.name,
                content=full_content,
                is_partial=True,
                round_number=round_num,
            )
        
        # 提取立场标签
        stance = self._extract_stance(full_content)
        
        # 记录到该智能体的历史
        agent.add_to_history("assistant", full_content)
        
        # 创建完整消息并添加到消息列表
        message = DebateMessage(
            agent_id=agent.id,
            agent_name=agent.name,
            content=full_content,
            stance=stance,
            round_number=round_num,
            timestamp=datetime.now().isoformat(),
        )
        self.messages.append(message)
        self._broadcast_message(agent.id, message)
        
        # Yield final chunk to signal completion
        yield DebateChunk(
            agent_id=agent.id,
            agent_name=agent.name,
            content="",
            is_partial=False,
            is_final=True,
            stance=stance,
            full_content=full_content,
            round_number=round_num,
            timestamp=datetime.now().isoformat(),
        )
    
    async def _call_llm(self, agent: MasterAgentData, user_message: str) -> str:
        """调用 LLM 生成智能体发言
        
        优先使用 SuperAgent adapter（提供工具调用能力），
        如不可用则回退到简单 LLM 调用。
        """
        # 优先使用 SuperAgent adapter（支持工具调用）
        if self._super_agent_adapter:
            try:
                response = await self._super_agent_adapter.generate_response(
                    agent=agent,
                    user_message=user_message,
                    conversation_history=agent.conversation_history,
                    debate_messages=self.messages,  # Pass all debate messages for context
                    topic=self.topic,
                )
                return response
            except Exception as e:
                logger.warning(f"SuperAgent adapter 调用失败: {e}, 回退到简单 LLM")
        
        # 回退到简单 LLM 调用
        messages = agent.build_messages(user_message)
        
        if self.llm_caller:
            try:
                # Try passing agent directly if the caller supports it
                import inspect
                sig = inspect.signature(self.llm_caller)
                if "agent" in sig.parameters:
                    response = await self.llm_caller(messages, agent=agent)
                else:
                    response = await self.llm_caller(messages)
                return response
            except Exception as e:
                logger.error(f"LLM 调用失败: {e}")
                return f"[{agent.name} 发言出错，请稍后重试]"
        else:
            # 没有 LLM 时返回占位符
            return f"[{agent.name}]: 这是一条占位发言。请配置 LLM 客户端以启用真实对话。"
    
    async def chat(self, messages: List[dict]) -> dict:
        """兼容性方法，用于 Host 调用 LLM 生成总结"""
        if self.llm_caller:
            try:
                content = await self.llm_caller(messages)
                return {"content": content}
            except Exception as e:
                logger.error(f"Host LLM 总结调用失败: {e}")
                return {"content": ""}
        return {"content": ""}
    
    def _extract_stance(self, content: str) -> str:
        """从发言内容中提取立场标签"""
        content_lower = content.lower()
        
        # 检查常见的立场标识
        if "[看多]" in content or "看多" in content[:50]:
            return "看多"
        elif "[看空]" in content or "看空" in content[:50]:
            return "看空"
        elif "[观望]" in content or "观望" in content[:50]:
            return "观望"
        elif "bullish" in content_lower:
            return "看多"
        elif "bearish" in content_lower:
            return "看空"
        
        return "观望"
    
    def _broadcast_message(self, sender_id: str, message: DebateMessage):
        """将消息广播到其他智能体的上下文"""
        for agent in self.agents:
            if agent.id != sender_id:
                # 将其他嘉宾的发言添加到历史
                context_msg = f"[{message.agent_name} {message.stance or ''}]: {message.content}"
                agent.add_to_history("user", context_msg)
    
    def get_debate_summary(self) -> DebateSummary:
        """获取辩论摘要"""
        if not self.messages:
            raise ValueError("辩论尚未开始")
        
        participants = [a.name for a in self.agents]
        bullish = sum(1 for m in self.messages if m.stance == "看多")
        bearish = sum(1 for m in self.messages if m.stance == "看空")
        neutral = sum(1 for m in self.messages if m.stance == "观望")
        
        return DebateSummary(
            stock_code=self.stock_info.get("code", ""),
            stock_name=self.stock_info.get("name", ""),
            participants=participants,
            consensus_points=[],  # 需要 LLM 提取
            divergence_points=[],  # 需要 LLM 提取
            bullish_count=bullish,
            bearish_count=bearish,
            neutral_count=neutral,
        )
    
    def clear(self):
        """清空辩论状态"""
        self.agents = []
        self.messages = []
        self.stock_info = {}
        self.is_running = False
