"""Master Agent Core Implementation.

This module defines the functional MasterAgent that inherits from QuantitativeAnalysisAgent.
It wraps the MasterPersona and enables the agent to use factor analysis tools autonomously.
"""

from typing import Any, AsyncGenerator, Dict, Optional, List

from loguru import logger
from agno.agent import Agent

from histock.agents.quantitative_agent.core import QuantitativeAnalysisAgent
from histock.agents.masters.models import MasterAgentData, MasterPersona
from histock.core.agent.responses import streaming
from histock.core.types import StreamResponse

class MasterAgent(QuantitativeAnalysisAgent):
    """
    Master Agent that acts as a persona-driven investor.
    Inherits from QuantitativeAnalysisAgent to possess factor analysis capabilities.
    """

    def __init__(self, persona: MasterPersona, context: str = "", **kwargs):
        """
        Initialize the Master Agent.

        Args:
            persona: The persona configuration for this agent.
            context: Initial context (e.g. stock data text).
            **kwargs: Arguments passed to BaseAgent/QuantitativeAnalysisAgent.
        """
        super().__init__(**kwargs)
        self.persona = persona
        self.context = context
        
        # Override the underlying agno.Agent's instructions with the Master Persona's prompt
        # We assume QuantitativeAnalysisAgent sets up self.quant_agent in its __init__
        
        # Combine system prompt with context if provided
        full_instructions = self._build_instructions()
        self.quant_agent.instructions = [full_instructions]
        
        # We might want to override the model if the persona specifies a custom model config
        # However, QuantitativeAnalysisAgent uses 'quantitative_agent' model config by default.
        # If persona has model_config, we might need to recreate the agent or set the model.
        # For now, we assume the default model is sufficient or handled by model adapter.
        
        logger.info(f"MasterAgent '{persona.name}' initialized with style '{persona.style.value}'")

    def _build_instructions(self) -> str:
        """Build the complete system instructions for the agent."""
        base_prompt = self.persona.get_full_system_prompt()
        
        # Append context if available
        if self.context:
            base_prompt += f"\n\n[Context]\n{self.context}"
            
        # Append tool usage hint
        base_prompt += "\n\n[Tool Capability]\nYou have access to quantitative analysis tools (e.g., evaluate_factor) and real-time market data tools (e.g., get_market_indices, get_breaking_news). You should use them to support your analysis when relevant, but always speak in your persona."
        
        return base_prompt

    async def stream(
        self,
        query: str,
        conversation_id: str,
        task_id: str,
        dependencies: Optional[Dict] = None,
    ) -> AsyncGenerator[StreamResponse, None]:
        """
        Stream response from the Master Agent.
        Overrides QuantitativeAnalysisAgent.stream to ensure proper persona handling.
        """
        logger.info(f"MasterAgent {self.persona.name} processing query: {query[:50]}...")
        
        # 1. Update instructions (in case context updated or date changed)
        # Note: QuantitativeAnalysisAgent might inject date context in its stream method.
        # We should leverage its logic if possible, or reimplement it.
        # QuantitativeAnalysisAgent.stream sets self.quant_agent.instructions dynamically.
        # We need to preserve our persona.
        
        # Let's manually handle the instruction update to mix Persona + Tool Instructions
        
        # Get date context (reusing logic from parent if accessible, or just getting it)
        # QuantitativeAnalysisAgent doesn't expose _get_date_context publically but we can access it or reimplement.
        from datetime import datetime, timedelta, timezone
        beijing_tz = timezone(timedelta(hours=8))
        now = datetime.now(beijing_tz)
        date_str = now.strftime("%Y-%m-%d %A %H:%M:%S")
        date_context = f"\n\nCurrent Date: {date_str}\n"

        # Update instructions
        self.quant_agent.instructions = [self._build_instructions() + date_context]

        # 2. Run the agent
        # We call the underlying agno.Agent directly to control the stream events
        current_tool_call: Optional[Dict[str, str]] = None
        
        try:
            # We treat the user query typically as a message to the persona
            response_stream = self.quant_agent.arun(
                query,
                stream=True,
                stream_intermediate_steps=True,
                session_id=conversation_id,
            )
            
            async for event in response_stream:
                if not event:
                    continue
                
                # Filter/Map events
                if event.event == "RunContent":
                    # This is the agent speaking
                    yield streaming.message_chunk(event.content)
                elif event.event == "ToolCallStarted":
                    # Emit tool call started
                    if event.tool:
                        current_tool_call = {
                            "id": event.tool.tool_call_id,
                            "name": event.tool.tool_name
                        }
                        yield streaming.tool_call_started(
                            event.tool.tool_call_id, event.tool.tool_name
                        )
                elif event.event == "ToolCallCompleted":
                    # Emit tool call completed
                    if event.tool:
                        current_tool_call = None # Clear tracking
                        yield streaming.tool_call_completed(
                            event.tool.result, event.tool.tool_call_id, event.tool.tool_name
                        )
            
            yield streaming.done()
            
        except Exception as e:
            logger.error(f"Error in MasterAgent stream: {e}")
            # If we have a dangling tool call, close it first
            if current_tool_call:
                yield streaming.tool_call_completed(
                    f"Error: Tool execution interrupted by agent failure: {str(e)}",
                    current_tool_call["id"],
                    current_tool_call["name"]
                )
            yield streaming.failed(str(e))

    def get_capabilities(self) -> Dict[str, Any]:
        """Get agent capabilities."""
        caps = super().get_capabilities()
        caps["name"] = self.persona.name
        caps["description"] = self.persona.description
        return caps
