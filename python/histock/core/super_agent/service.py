"""Service façade for the super agent orchestration stage."""

from __future__ import annotations

from typing import AsyncIterator, Optional

from histock.core.types import UserInput

from .core import SuperAgent, SuperAgentOutcome


class SuperAgentService:
    """Thin wrapper to expose SuperAgent behaviour as a service."""

    def __init__(self, super_agent: SuperAgent | None = None) -> None:
        self._super_agent = super_agent or SuperAgent()
        self._master_factory = None  # Lazy-loaded

    @property
    def name(self) -> str:
        return self._super_agent.name

    def _get_master_factory(self):
        """Lazily import and return the MasterAgentFactory."""
        if self._master_factory is None:
            from histock.agents.masters.factory import get_master_factory

            self._master_factory = get_master_factory()
        return self._master_factory

    def get_master_persona(self, master_id: str) -> Optional[tuple[str, str]]:
        """Retrieve Master persona by ID.

        Returns:
            Tuple of (full_system_prompt, master_display_name) if found, else None.
        """
        factory = self._get_master_factory()
        persona = factory.get(master_id)
        if persona:
            return (persona.get_full_system_prompt(), persona.name)
        return None

    def is_master_agent(self, agent_name: str) -> bool:
        """Check if the given agent name corresponds to a Master Agent."""
        factory = self._get_master_factory()
        return factory.get(agent_name) is not None

    async def run(
        self,
        user_input: UserInput,
        persona_prompt: Optional[str] = None,
        session_id_override: Optional[str] = None,
    ) -> AsyncIterator[str | SuperAgentOutcome]:
        """Run the super agent with optional persona injection.

        Args:
            user_input: User's input to process.
            persona_prompt: Optional persona system prompt for Master Agents.
            session_id_override: Optional session_id for per-Master context persistence.
        """
        async for item in self._super_agent.run(
            user_input,
            persona_prompt=persona_prompt,
            session_id_override=session_id_override,
        ):
            yield item
