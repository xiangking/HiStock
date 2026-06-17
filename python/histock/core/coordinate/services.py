"""Helper utilities for composing orchestrator service dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from histock.core.agent.runtime import (
    LocalAgentRegistry,
    LocalAgentRuntime,
    get_local_agent_registry,
    get_local_agent_runtime,
)
from histock.core.conversation import (
    ConversationManager,
    SQLiteConversationStore,
    SQLiteItemStore,
)
from histock.core.conversation.service import ConversationService
from histock.core.event.service import EventResponseService
from histock.core.plan.service import PlanService
from histock.core.super_agent import SuperAgentService
from histock.core.task.executor import TaskExecutor
from histock.core.task.locator import get_task_service
from histock.core.task.service import TaskService
from histock.utils import resolve_db_path


@dataclass(frozen=True)
class AgentServiceBundle:
    """Aggregate all services required by ``AgentOrchestrator``.

    The bundle guarantees that conversation-oriented objects share the same
    ``ConversationManager`` instance so that persistence is consistent even
    when individual services are overridden by callers. This also centralises
    the default construction logic, reducing the amount of dependency wiring
    inside the orchestrator itself.
    """

    agent_registry: LocalAgentRegistry
    agent_runtime: LocalAgentRuntime
    conversation_service: ConversationService
    event_service: EventResponseService
    task_service: TaskService
    plan_service: PlanService
    super_agent_service: SuperAgentService
    task_executor: TaskExecutor

    @classmethod
    def compose(
        cls,
        *,
        conversation_service: Optional[ConversationService] = None,
        event_service: Optional[EventResponseService] = None,
        plan_service: Optional[PlanService] = None,
        super_agent_service: Optional[SuperAgentService] = None,
        task_executor: Optional[TaskExecutor] = None,
    ) -> "AgentServiceBundle":
        """Create a bundle, constructing any missing services with defaults."""

        registry = get_local_agent_registry()
        runtime = get_local_agent_runtime()

        if conversation_service is not None:
            conv_service = conversation_service
        elif event_service is not None:
            conv_service = event_service.conversation_service
        else:
            base_manager = ConversationManager(
                conversation_store=SQLiteConversationStore(resolve_db_path()),
                item_store=SQLiteItemStore(resolve_db_path()),
            )
            conv_service = ConversationService(manager=base_manager)

        event_service = event_service or EventResponseService(
            conversation_service=conv_service
        )
        # Prefer the process-local singleton for task service
        t_service = get_task_service()
        p_service = plan_service or PlanService(registry)
        sa_service = super_agent_service or SuperAgentService()
        executor = task_executor or TaskExecutor(
            agent_runtime=runtime,
            task_service=t_service,
            event_service=event_service,
            conversation_service=conv_service,
        )

        return cls(
            agent_registry=registry,
            agent_runtime=runtime,
            conversation_service=conv_service,
            event_service=event_service,
            task_service=t_service,
            plan_service=p_service,
            super_agent_service=sa_service,
            task_executor=executor,
        )
