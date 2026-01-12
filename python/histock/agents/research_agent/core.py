import os
from typing import AsyncGenerator, Dict, Optional

from datetime import datetime, timedelta, timezone

from agno.agent import Agent
from agno.db.in_memory import InMemoryDb
from edgar import set_identity
from loguru import logger

import histock.utils.model as model_utils_mod
from histock.agents.research_agent.knowledge import get_knowledge
from histock.agents.research_agent.prompts import (
    KNOWLEDGE_AGENT_EXPECTED_OUTPUT,
    KNOWLEDGE_AGENT_INSTRUCTION,
)
from histock.agents.research_agent.sources import (
    fetch_ashare_filings,
    fetch_event_sec_filings,
    fetch_periodic_sec_filings,
    web_search,
)
from histock.agents.utils.context import build_ctx_from_dep
from histock.core.agent import streaming
from histock.core.types import BaseAgent, StreamResponse
from histock.utils.env import agent_debug_mode_enabled


class ResearchAgent(BaseAgent):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        tools = [
            fetch_periodic_sec_filings,
            fetch_event_sec_filings,
            fetch_ashare_filings,
            web_search,
        ]
        # Lazily obtain knowledge; disable search if unavailable
        knowledge = get_knowledge()
        self.knowledge_research_agent = Agent(
            model=model_utils_mod.get_model_for_agent("research_agent"),
            instructions=[KNOWLEDGE_AGENT_INSTRUCTION],
            expected_output=KNOWLEDGE_AGENT_EXPECTED_OUTPUT,
            tools=tools,
            knowledge=knowledge,
            db=InMemoryDb(),
            # context
            search_knowledge=knowledge is not None,
            # Disable automatic datetime to avoid server timezone (ET) usage
            add_datetime_to_context=False,
            # We handle history manually via dependencies if needed, or rely on ephemeral agent
            add_history_to_context=True,
            num_history_runs=3,
            read_chat_history=True,
            enable_session_summaries=True,
            # configuration
            debug_mode=agent_debug_mode_enabled(),
        )
        # Configure EDGAR identity only when SEC_EMAIL is present
        sec_email = os.getenv("SEC_EMAIL")
        if sec_email:
            set_identity(sec_email)
        else:
            logger.warning(
                "SEC_EMAIL not set; EDGAR identity is not configured for ResearchAgent."
            )

    def _get_date_context(self) -> str:
        """Get date context in UTC+8 (Beijing time)."""
        # UTC+8
        beijing_tz = timezone(timedelta(hours=8))
        now = datetime.now(beijing_tz)
        current_date_str = now.strftime("%Y-%m-%d %A %H:%M:%S")
        return f"\n\nCurrent Date and Time (Beijing): {current_date_str}\n"

    async def stream(
        self,
        query: str,
        conversation_id: str,
        task_id: str,
        dependencies: Optional[Dict] = None,
    ) -> AsyncGenerator[StreamResponse, None]:
        # Inject current date into instructions
        date_context = self._get_date_context()
        # Ensure instruction is a list of strings if it was a list
        base_instructions = self.knowledge_research_agent.instructions
        if isinstance(base_instructions, list):
            base_instructions = "\n".join(base_instructions)
            
        dynamic_instructions = base_instructions + date_context

        # Prepare history if provided
        history_messages = []
        if dependencies and "history_messages" in dependencies:
            history_messages = dependencies["history_messages"]
            if history_messages:
                logger.info(f"Injecting {len(history_messages)} history messages into ResearchAgent")

        # Create ephemeral agent for this run key to handle dynamic instructions
        executor_agent = Agent(
            model=self.knowledge_research_agent.model,
            tools=self.knowledge_research_agent.tools,
            knowledge=self.knowledge_research_agent.knowledge,
            instructions=dynamic_instructions,
            # context
            add_datetime_to_context=False, # We injected it manually
            add_history_to_context=True,
            read_chat_history=True,
            debug_mode=self.knowledge_research_agent.debug_mode,
        )

        response_stream = executor_agent.arun(
            query,
            stream=True,
            stream_intermediate_steps=True,
            session_id=conversation_id,
            add_dependencies_to_context=True,
            dependencies=build_ctx_from_dep(dependencies),
            history=history_messages,
        )
        async for event in response_stream:
            if event.event == "RunContent":
                yield streaming.message_chunk(event.content)
            elif event.event == "ToolCallStarted":
                yield streaming.tool_call_started(
                    event.tool.tool_call_id, event.tool.tool_name
                )
            elif event.event == "ToolCallCompleted":
                yield streaming.tool_call_completed(
                    event.tool.result, event.tool.tool_call_id, event.tool.tool_name
                )
        logger.info("Financial data analysis completed")

        yield streaming.done()

    async def run(self, query: str, **kwargs) -> str:
        """Run research agent and return response."""
        # Inject current date into instructions
        date_context = self._get_date_context()
        base_instructions = self.knowledge_research_agent.instructions
        if isinstance(base_instructions, list):
            base_instructions = "\n".join(base_instructions)
        dynamic_instructions = base_instructions + date_context

        executor_agent = Agent(
            model=self.knowledge_research_agent.model,
            tools=self.knowledge_research_agent.tools,
            knowledge=self.knowledge_research_agent.knowledge,
            instructions=dynamic_instructions,
            add_datetime_to_context=False,
            add_history_to_context=True,
            debug_mode=self.knowledge_research_agent.debug_mode,
        )
        
        # Prepare history if provided (extract from dependencies in kwargs if available)
        dependencies = kwargs.get("dependencies")
        history_messages = []
        if dependencies and "history_messages" in dependencies:
            history_messages = dependencies["history_messages"]
            if history_messages:
                logger.info(f"Injecting {len(history_messages)} history messages into ResearchAgent.run")
        
        response = await executor_agent.arun(query, history=history_messages)
        return response.content
