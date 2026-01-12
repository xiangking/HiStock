"""News Agent Core Implementation."""

from datetime import datetime, timedelta, timezone
from typing import Any, AsyncGenerator, Dict, Optional

from agno.agent import Agent
from loguru import logger

from histock.adapters.models import create_model_for_agent
from histock.config.manager import get_config_manager
from histock.core.agent.responses import streaming
from histock.core.types import BaseAgent, StreamResponse

from .prompts import NEWS_AGENT_INSTRUCTIONS
from .tools import get_breaking_news, get_financial_news, web_search


class NewsAgent(BaseAgent):
    """News Agent for fetching and analyzing news."""

    def __init__(self, **kwargs):
        """Initialize the News Agent."""
        super().__init__(**kwargs)
        # Load agent configuration
        self.config_manager = get_config_manager()
        self.agent_config = self.config_manager.get_agent_config("news_agent")

        # Load tools based on configuration
        available_tools = []

        available_tools.extend([web_search, get_breaking_news, get_financial_news])

        # Use create_model_for_agent to load agent-specific configuration
        self.knowledge_news_agent = Agent(
            model=create_model_for_agent("news_agent"),
            tools=available_tools,
            instructions=NEWS_AGENT_INSTRUCTIONS,
        )

        logger.info("NewsAgent initialized with news tools")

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
        """Stream news responses."""
        logger.info(
            f"Processing news query: {query[:100]}{'...' if len(query) > 100 else ''}"
        )

        # Inject current date into instructions
        date_context = self._get_date_context()
        dynamic_instructions = NEWS_AGENT_INSTRUCTIONS + date_context
        
        # Prepare history if provided
        history_messages = []
        if dependencies and "history_messages" in dependencies:
            history_messages = dependencies["history_messages"]
            if history_messages:
                logger.info(f"Injecting {len(history_messages)} history messages into NewsAgent context")
                for i, msg in enumerate(history_messages[-2:]):  # Log last 2 messages for debug
                    logger.debug(f"History context [{i}]: {msg}")

        # Determine which agent executor to use (static default or dynamic user-specific)
        # Create an ephemeral agent with the dynamic instructions to avoid side-effects
        executor_agent = Agent(
            model=self.knowledge_news_agent.model,
            tools=self.knowledge_news_agent.tools,
            instructions=dynamic_instructions,
            # history=history_messages, # Removed: Agent init does not accept history
            add_history_to_context=True,
        )

        # Check for model configuration override in dependencies
        if dependencies and dependencies.get("model_config"):
            try:
                model_config = dependencies.get("model_config")
                logger.info(f"Using dynamic model config from dependencies: {model_config}")
                
                # Create a dynamic model instance based on user config
                from histock.adapters.models.factory import create_model
                
                # Create a dynamic model instance based on user config
                dynamic_model = create_model(
                    provider=model_config.get("provider"),
                    model_id=model_config.get("model_id"),
                    parameters=model_config.get("parameters", {})
                )
                
                # Create an ephemeral agent with the new model AND dynamic instructions
                executor_agent = Agent(
                    model=dynamic_model,
                    tools=self.knowledge_news_agent.tools, # Reuse tools
                    instructions=dynamic_instructions, # Use date-aware instructions
                    # history=history_messages, # Removed: Agent init does not accept history
                    add_history_to_context=True,
                )
            except Exception as e:
                logger.error(f"Failed to create dynamic agent from config, falling back to default ephemeral agent: {e}")

        try:
            response_stream = executor_agent.arun(
                query,
                stream=True,
                stream_intermediate_steps=True,
                session_id=conversation_id,
                history=history_messages, # Added: Pass history to arun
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

            yield streaming.done()
            logger.info("News query processed successfully")

        except Exception as e:
            logger.error(f"Error processing news query: {str(e)}")
            logger.exception("Full error details:")
            yield {"type": "error", "content": f"Error processing news query: {str(e)}"}

    async def run(self, query: str, **kwargs) -> str:
        """Run news agent and return response."""
        logger.info(
            f"Running news agent with query: {query[:100]}{'...' if len(query) > 100 else ''}"
        )

        try:
            logger.debug("Starting news agent processing")

            # Inject current date into instructions for run method as well
            date_context = self._get_date_context()
            dynamic_instructions = NEWS_AGENT_INSTRUCTIONS + date_context

            # Create an ephemeral agent with the dynamic instructions
            executor_agent = Agent(
                model=self.knowledge_news_agent.model,
                tools=self.knowledge_news_agent.tools,
                instructions=dynamic_instructions,
            )

            # Get the complete response from the executor agent
            response = await executor_agent.arun(query)

            logger.info("News agent query completed successfully")
            logger.debug(f"Response length: {len(str(response.content))} characters")

            return response.content

        except Exception as e:
            logger.error(f"Error in NewsAgent run: {e}")
            logger.exception("Full error details:")
            return f"Error processing news query: {str(e)}"

    def get_capabilities(self) -> Dict[str, Any]:
        """Get agent capabilities."""
        logger.debug("Retrieving news agent capabilities")

        capabilities = {
            "name": "News Agent",
            "description": "Professional news agent for fetching and analyzing news",
            "tools": [
                {
                    "name": "web_search",
                    "description": "Search for general news and information",
                },
                {
                    "name": "get_breaking_news",
                    "description": "Get latest breaking news",
                },
                {
                    "name": "get_financial_news",
                    "description": "Get financial and market news",
                },
            ],
            "supported_queries": [
                "Latest news",
                "Breaking news",
                "Financial news",
                "Market updates",
                "Topic-specific news search",
            ],
        }

        logger.debug("Capabilities retrieved successfully")
        return capabilities
