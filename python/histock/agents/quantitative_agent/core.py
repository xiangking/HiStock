"""QuantitativeAnalysisAgent Core Implementation.

A quantitative analysis agent for factor evaluation, stock screening, and scoring.
"""

from typing import Any, AsyncGenerator, Dict, Optional

from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from loguru import logger

from histock.adapters.models import create_model_for_agent
from histock.config.manager import get_config_manager
from histock.core.agent.responses import streaming
from histock.core.types import AgentDependencies, AgentStreamEvent, BaseAgent
from histock.utils.env import agent_debug_mode_enabled

from histock.agents.news_agent.tools import (
    get_breaking_news,
    get_financial_news,
    get_market_indices,
)
from .prompts import (
    SPECIFIC_FACTOR_INSTRUCTION,
    GENERAL_QUANT_INSTRUCTION,
    QUANT_AGENT_EXPECTED_OUTPUT,
)
from .tools import (
    compare_stocks_on_factor,
    evaluate_factor,
    evaluate_multiple_factors,
    get_available_factors,
    get_available_variables,
    get_stock_score,
    resolve_company_name,
)


class QuantitativeAnalysisAgent(BaseAgent):
    """Quantitative Analysis Agent for factor evaluation and stock scoring."""

    def __init__(self, **kwargs):
        """Initialize the Quantitative Analysis Agent."""
        super().__init__(**kwargs)
        # Load agent configuration
        self.config_manager = get_config_manager()
        
        # Define available tools
        available_tools = [
            # Factor tools
            evaluate_factor,
            evaluate_multiple_factors,
            get_stock_score,
            get_available_factors,
            get_available_variables,
            compare_stocks_on_factor,
            # Market Data tools (from News Agent)
            get_market_indices,
            get_breaking_news,
            get_financial_news,
            # Search tool
            resolve_company_name,
        ]

        # Create the underlying agent with conversation memory
        # Use SqliteDb for persistent memory across restarts/re-instantiations
        self.quant_agent = Agent(
            model=create_model_for_agent("quantitative_agent"),
            tools=available_tools,
            instructions=[GENERAL_QUANT_INSTRUCTION],
            expected_output=QUANT_AGENT_EXPECTED_OUTPUT,
            # Enable persistent conversation memory
            db=SqliteDb(session_table="quantitative_agent_sessions", db_url="sqlite:///histock_agents.db"),
            add_datetime_to_context=True,
            add_history_to_context=True,
            num_history_runs=5,
            read_chat_history=True,
            # Disable session summaries to avoid 'response_format' API errors with DeepSeek
            enable_session_summaries=False,
            # Debug mode
            debug_mode=agent_debug_mode_enabled(),
        )

        logger.info("QuantitativeAnalysisAgent initialized with factor tools and conversation memory")

    async def stream(
        self,
        query: str,
        conversation_id: str,
        task_id: str,
        dependencies: Optional[Dict] = None,
    ) -> AsyncGenerator[AgentStreamEvent, None]:
        """Stream quantitative analysis responses."""
        logger.info(
            f"Processing quant query: {query[:100]}{'...' if len(query) > 100 else ''}"
        )

        try:
            agent_dependencies = AgentDependencies.from_mapping(dependencies)
            # Determine appropriate instruction based on query content
            is_specific = self._has_quantitative_factors(query, agent_dependencies)
            
            instruction = SPECIFIC_FACTOR_INSTRUCTION if is_specific else GENERAL_QUANT_INSTRUCTION
            
            # If we have specific factors in dependencies, we should inject them into the query 
            # for the LLM to see, even if they aren't in the user-visible query string.
            effective_query = query
            if is_specific and agent_dependencies.quantitative_factors:
                factor_context = agent_dependencies.quantitative_factors
                # Prepend to query for LLM context, but this won't change the history
                # if the agent manages history separately.
                effective_query = f"[System: User attached Quantitative Factors]\n{factor_context}\n\n[User Message]\n{query}"
                logger.debug("Injecting factor context into query for LLM")

            # Dynamically update agent instructions
            self.quant_agent.instructions = [instruction]
            
            response_stream = self.quant_agent.arun(
                effective_query,
                stream=True,
                stream_intermediate_steps=True,
                session_id=conversation_id,
            )
            async for event in response_stream:
                if not event:
                    continue
                
                logger.debug(f"Quant agent event: {event.event}")
                if event.event == "RunContent":
                    yield streaming.message_chunk(event.content)
                elif event.event == "ToolCallStarted":
                    if event.tool:
                        yield streaming.tool_call_started(
                            event.tool.tool_call_id, event.tool.tool_name
                        )
                elif event.event == "ToolCallCompleted":
                    if event.tool:
                        yield streaming.tool_call_completed(
                            event.tool.result, event.tool.tool_call_id, event.tool.tool_name
                        )

            yield streaming.done()
            logger.info("Quant query processed successfully")

        except Exception as e:
            logger.error(f"Error processing quant query: {str(e)}")
            logger.exception("Full error details:")
            yield streaming.failed(str(e))

    async def run(self, query: str, **kwargs) -> str:
        """Run quantitative agent and return response."""
        logger.info(
            f"Running quant agent with query: {query[:100]}{'...' if len(query) > 100 else ''}"
        )

        try:
            dependencies = AgentDependencies.from_mapping(kwargs.get("dependencies"))
            # Determine appropriate instruction based on query content
            is_specific = self._has_quantitative_factors(query, dependencies)
            
            instruction = SPECIFIC_FACTOR_INSTRUCTION if is_specific else GENERAL_QUANT_INSTRUCTION
            
            # Dynamically update agent instructions
            self.quant_agent.instructions = [instruction]
            
            # Inject factors if present in dependencies
            effective_query = query
            if is_specific and dependencies.quantitative_factors:
                factor_context = dependencies.quantitative_factors
                effective_query = f"[System: User attached Quantitative Factors]\n{factor_context}\n\n[User Message]\n{query}"

            response = await self.quant_agent.arun(effective_query)
            logger.info("Quant agent query completed successfully")
            return response.content

        except Exception as e:
            logger.error(f"Error in QuantitativeAnalysisAgent run: {e}")
            logger.exception("Full error details:")
            return f"Error processing query: {str(e)}"

            return f"Error processing query: {str(e)}"

    def _has_quantitative_factors(
        self,
        query: str,
        dependencies: AgentDependencies | dict[str, Any] | None = None,
    ) -> bool:
        """Check if request includes quantitative factors either in query or dependencies."""
        if "[System: User attached Quantitative Factors]" in query:
            return True

        if AgentDependencies.from_mapping(dependencies).quantitative_factors:
            return True

        return False

    def get_capabilities(self) -> Dict[str, Any]:
        """Get agent capabilities."""
        return {
            "name": "quantitative_agent",
            "description": "Quantitative Analysis Agent providing factor evaluation, stock comparison, and comprehensive scoring services",
            "tools": [
                {
                    "name": "evaluate_factor",
                    "description": "Evaluate a single factor's performance on a specified stock",
                },
                {
                    "name": "evaluate_multiple_factors",
                    "description": "Evaluate multiple factors' performance on a specified stock",
                },
                {
                    "name": "get_stock_score",
                    "description": "Calculate comprehensive quantitative score for a stock",
                },
                {
                    "name": "get_available_factors",
                    "description": "Get a list of all available system factors",
                },
                {
                    "name": "get_available_variables",
                    "description": "Get a list of all available factor variables",
                },
                {
                    "name": "resolve_company_name",
                    "description": "Find the stock ticker code for a given company name",
                },
            ],
            "supported_queries": [
                "Evaluate stock factors",
                "Quantitative scoring",
                "Factor analysis",
                "Fundamental analysis",
                "Technical analysis",
            ],
        }
