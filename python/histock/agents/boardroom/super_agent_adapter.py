"""Adapter to integrate Agent with tools for Boardroom DebateRoom.

This adapter provides intelligent responses with tool access for debate participants,
using direct Agno Agent calls with persona injection and debate context.
"""

from typing import Optional, List, AsyncGenerator
from loguru import logger

from agno.agent import Agent
from histock.agents.masters.models import DebateChunk, DebateMessage, DebateSummary, MasterAgentData
from histock.utils.model import get_model_for_agent


class BoardroomSuperAgentAdapter:
    """Adapter that creates persona-injected agents for Boardroom debates.
    
    Key features:
    - Creates Agent with master persona as system prompt
    - Includes full debate history for context
    - Returns natural language responses (no structured JSON)
    """
    
    def __init__(self, debate_id: str):
        """Initialize adapter for a specific debate session.
        
        Args:
            debate_id: Unique identifier for this debate session.
        """
        self.debate_id = debate_id
        self._model = None
    
    def _get_model(self):
        """Lazy load the model."""
        if self._model is None:
            try:
                self._model = get_model_for_agent("boardroom")
            except Exception:
                try:
                    self._model = get_model_for_agent("super_agent")
                except Exception as e:
                    logger.warning(f"BoardroomAdapter: Failed to get model: {e}")
        return self._model
    
    async def generate_response(
        self,
        agent: MasterAgentData,
        user_message: str,
        conversation_history: Optional[List[dict]] = None,
        debate_messages: Optional[List] = None,
        topic: Optional[str] = None,
    ) -> str:
        """Generate a response using Agent with master persona.
        
        Args:
            agent: The MasterAgent instance with persona configuration.
            user_message: The current prompt/question for the agent.
            conversation_history: Optional prior messages in agent's own history.
            debate_messages: All debate messages so far (from all participants).
            
        Returns:
            The generated response content as a string.
        """
        model = self._get_model()
        if model is None:
            logger.warning("BoardroomAdapter: No model available, returning placeholder")
            return f"[{agent.name} 暂时无法回复 - 未配置模型]"
        
        # Build the full system prompt from persona
        system_prompt = agent.persona.get_full_system_prompt()
        
        # Add debate context (stock data)
        if agent.context:
            system_prompt = f"{system_prompt}\n\n【当前讨论的股票数据】\n{agent.context}"
        
        # Add all debate messages as context (this is the key fix!)
        if debate_messages:
            debate_history = "\n\n".join([
                f"【{msg.agent_name}】({msg.stance or '无立场'}):\n{msg.content}"
                for msg in debate_messages
                if msg.agent_id != "host"  # Skip host messages for brevity
            ])
            if debate_history:
                system_prompt = f"{system_prompt}\n\n【其他嘉宾的观点】\n{debate_history}"
        
        # Add instruction to respond in natural language
        hint_text = """
【重要提示】
- 你正在参与一场投资辩论，请直接发表你的观点"""
        if topic:
            hint_text += f"\n- **请紧扣议题【{topic}】进行讨论，切勿跑题**"
        
        hint_text += """
- 先表明立场（看多/看空/观望），再阐述理由
- 可以点评和回应其他嘉宾的观点
- **必须使用第一人称发言，严格保持你的人设特点**
- **禁止直接复制或复述上下文中的报告内容，而是要用你的口吻进行点评**"""

        system_prompt = f"{system_prompt}\n{hint_text}"
        
        # Create temporary agent for this response
        temp_agent = Agent(
            model=model,
            instructions=[system_prompt],
            markdown=True,
            add_datetime_to_context=True,
        )
        
        # Build history from agent's conversation history
        history = []
        if conversation_history:
            history = conversation_history[-5:]  # Limit to last 5
        
        try:
            response = await temp_agent.arun(
                user_message,
                history=history,
            )
            return response.content
        except Exception as e:
            logger.error(f"BoardroomAdapter: Error generating response: {e}")
            return f"[{agent.name} 发言出错: {str(e)[:50]}]"
    
    async def generate_response_stream(
        self,
        agent: MasterAgentData,
        user_message: str,
        conversation_history: Optional[List[dict]] = None,
        debate_messages: Optional[List] = None,
        topic: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """流式生成响应，逐 token 返回。
        
        Args:
            agent: The MasterAgent instance with persona configuration.
            user_message: The current prompt/question for the agent.
            conversation_history: Optional prior messages in agent's own history.
            debate_messages: All debate messages so far (from all participants).
            topic: Optional debate topic.
            
        Yields:
            Content chunks as they are generated.
        """
        model = self._get_model()
        if model is None:
            logger.warning("BoardroomAdapter: No model available, returning placeholder")
            yield f"[{agent.name} 暂时无法回复 - 未配置模型]"
            return
        
        # Build the full system prompt from persona
        system_prompt = agent.persona.get_full_system_prompt()
        
        # Add debate context (stock data)
        if agent.context:
            system_prompt = f"{system_prompt}\n\n【当前讨论的股票数据】\n{agent.context}"
        
        # Add all debate messages as context
        if debate_messages:
            debate_history = "\n\n".join([
                f"【{msg.agent_name}】({msg.stance or '无立场'}):\n{msg.content}"
                for msg in debate_messages
                if msg.agent_id != "host"
            ])
            if debate_history:
                system_prompt = f"{system_prompt}\n\n【其他嘉宾的观点】\n{debate_history}"
        
        # Add instruction to respond in natural language
        hint_text = """
【重要提示】
- 你正在参与一场投资辩论，请直接发表你的观点"""
        if topic:
            hint_text += f"\n- **请紧扣议题【{topic}】进行讨论，切勿跑题**"
        
        hint_text += """
- 先表明立场（看多/看空/观望），再阐述理由
- 可以点评和回应其他嘉宾的观点
- **必须使用第一人称发言，严格保持你的人设特点**
- **禁止直接复制或复述上下文中的报告内容，而是要用你的口吻进行点评**"""

        system_prompt = f"{system_prompt}\n{hint_text}"
        
        # Create temporary agent for this response
        temp_agent = Agent(
            model=model,
            instructions=[system_prompt],
            markdown=True,
            add_datetime_to_context=True,
        )
        
        # Build history from agent's conversation history
        history = []
        if conversation_history:
            history = conversation_history[-5:]
        
        try:
            # Use streaming mode. 
            # Note: arun(stream=True) returns an async generator, so we iterate directly.
            async for event in temp_agent.arun(
                user_message,
                history=history,
                stream=True,
                stream_intermediate_steps=True,
            ):
                # Check event type and extract content
                # logger.info(f"Stream event type: {type(event)}")
                
                # Prioritize delta (incremental update)
                if hasattr(event, 'delta') and event.delta:
                    yield event.delta
                elif hasattr(event, 'content') and event.content:
                    # Only yield content if no delta is present (fallback or non-streaming chunk)
                    yield event.content
        except Exception as e:
            logger.error(f"BoardroomAdapter: Error in streaming response: {e}")
            yield f"[{agent.name} 发言出错: {str(e)[:50]}]"
