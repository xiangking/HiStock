import asyncio
from enum import Enum
from typing import AsyncIterator, Optional

from agno.agent import Agent
from agno.db.in_memory import InMemoryDb
from loguru import logger
from pydantic import BaseModel, Field

import histock.utils.model as model_utils_mod
from histock.core.super_agent.prompts import (
    SUPER_AGENT_INSTRUCTION,
    MASTER_AGENT_CORE_INSTRUCTION,
)
from histock.core.types import UserInput
from histock.utils.env import agent_debug_mode_enabled
from histock.tools.factor_tools import check_factor_signal


class SuperAgentDecision(str, Enum):
    ANSWER = "answer"
    HANDOFF_TO_PLANNER = "handoff_to_planner"


class SuperAgentOutcome(BaseModel):
    decision: SuperAgentDecision = Field(..., description="Super Agent's decision")
    # Optional enriched result data
    answer_content: Optional[str] = Field(
        None, description="Optional direct answer when decision is 'answer'"
    )
    enriched_query: Optional[str] = Field(
        None, description="Optional concise restatement to forward to Planner"
    )
    reason: Optional[str] = Field(None, description="Brief rationale for the decision")


class SuperAgent:
    """Lightweight Super Agent that triages user intent before planning.

    Minimal stub implementation: returns HANDOFF_TO_PLANNER immediately.
    Future versions can stream content, ask for user input via callback,
    or directly produce tasks/plans.
    """

    name: str = "HiStockAgent"

    def __init__(self) -> None:
        # Lazy initialize: avoid constructing Agent at startup
        self.agent: Optional[Agent] = None

    def _get_or_init_agent(self) -> Optional[Agent]:
        """Create the underlying agent on first use.

        Returns the initialized Agent or None if initialization fails.
        """

        def _build_agent(with_model) -> Agent:
            # Disable session summaries for DashScope models
            # DashScope requires 'json' word in messages when using response_format: json_object
            # but agno's internal summary feature doesn't include this, causing 400 errors
            enable_summaries = not model_utils_mod.model_should_use_json_mode(
                with_model
            )

            return Agent(
                model=with_model,
                parser_model=with_model,
                markdown=False,
                debug_mode=agent_debug_mode_enabled(),
                instructions=[SUPER_AGENT_INSTRUCTION],
                # expected_output=SUPER_AGENT_EXPECTED_OUTPUT,
                output_schema=SuperAgentOutcome,
                use_json_mode=model_utils_mod.model_should_use_json_mode(with_model),
                db=InMemoryDb(),
                add_datetime_to_context=True,
                add_history_to_context=True,
                num_history_runs=5,
                read_chat_history=True,
                enable_session_summaries=enable_summaries,
                tools=[check_factor_signal],
            )

        try:
            expected_model = model_utils_mod.get_model_for_agent("super_agent")
        except Exception as e:
            logger.warning(f"SuperAgent: failed to resolve expected model: {e}")
            expected_model = None

        # Initialize if not present
        if self.agent is None:
            if expected_model is None:
                self.agent = None
                return None
            try:
                self.agent = _build_agent(expected_model)
                return self.agent
            except Exception as e:
                logger.warning(f"SuperAgent: initialization failed: {e}")
                self.agent = None
                return None

        # If present, check consistency with current environment-configured model
        try:
            current = getattr(self.agent, "model", None)
            current_pair = (
                getattr(current, "id", None),
                getattr(current, "provider", None),
            )
        except Exception:
            current_pair = (None, None)

        try:
            expected_pair = (
                getattr(expected_model, "id", None),
                getattr(expected_model, "provider", None),
            )
        except Exception:
            expected_pair = current_pair

        needs_restart = expected_model is not None and (current_pair != expected_pair)

        if needs_restart:
            logger.info(
                f"SuperAgent: detected model change {current_pair} -> {expected_pair}, restarting agent"
            )
            try:
                self.agent = _build_agent(expected_model)
            except Exception as e:
                logger.warning(
                    f"SuperAgent: restart failed, continuing with existing agent: {e}"
                )

        return self.agent

    async def run(
        self,
        user_input: UserInput,
        persona_prompt: Optional[str] = None,
        session_id_override: Optional[str] = None,
    ) -> AsyncIterator[str | SuperAgentOutcome]:
        """Run super agent triage.

        Args:
            user_input: The user's input to process.
            persona_prompt: Optional persona system prompt to inject (for Master Agents).
            session_id_override: Optional session_id override for per-Master context persistence.
        """
        await asyncio.sleep(0)
        agent = self._get_or_init_agent()
        if agent is None:
            # Fallback: handoff directly to planner without super agent model
            yield SuperAgentOutcome(
                decision=SuperAgentDecision.HANDOFF_TO_PLANNER,
                enriched_query=user_input.query,
                reason="SuperAgent 不可用：缺少模型或提供商配置。\nSuperAgent unavailable: missing model/provider configuration",
            )
            return

        # Temporarily inject persona prompt if provided
        original_instructions = list(agent.instructions) if agent.instructions else []
        if persona_prompt:
            # For Master Agents, we use a different core identity that emphasizes roleplay
            agent.instructions = [persona_prompt, MASTER_AGENT_CORE_INSTRUCTION]

        try:
            model = agent.model
            model_description = f"{model.id} (via {model.provider})"
        except Exception:
            model_description = "unknown model/provider"

        # Determine session_id: use override if provided, else fallback to conversation_id
        effective_session_id = session_id_override or user_input.meta.conversation_id

        try:
            async for response in agent.arun(
                user_input.query,
                session_id=effective_session_id,
                user_id=user_input.meta.user_id,
                add_history_to_context=True,
                stream=True,
            ):
                if response.content_type == "str":
                    yield response.content
                    continue

                # Only process non-string content as final outcome
                final_outcome = response.content
                if not isinstance(final_outcome, SuperAgentOutcome):
                    answer_content = (
                        f"SuperAgent 生成了格式错误的响应：`{final_outcome}`。\n"
                        f"SuperAgent produced a malformed response: `{final_outcome}`. "
                        f"请检查您的模型 `{model_description}` 的能力并稍后重试。\n"
                        f"Please check the capabilities of your model `{model_description}` and try again later."
                    )
                    final_outcome = SuperAgentOutcome(
                        decision=SuperAgentDecision.ANSWER,
                        answer_content=answer_content,
                    )

                yield final_outcome

        except Exception as e:
            yield SuperAgentOutcome(
                decision=SuperAgentDecision.ANSWER,
                answer_content=(
                    f"SuperAgent 遇到错误：{e}。\n"
                    f"SuperAgent encountered an error: {e}."
                    f"请检查您的模型 `{model_description}` 的能力并稍后重试。\n"
                    f"Please check the capabilities of your model `{model_description}` and try again later."
                ),
                reason=f"SuperAgent execution failed: {str(e)}",
            )
        finally:
            # Restore original instructions if we injected a persona
            if original_instructions is not None:
                agent.instructions = original_instructions

