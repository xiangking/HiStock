from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from pydantic import BaseModel

from histock.core.agent.responses import EventPredicates
from histock.core.event.factory import ResponseFactory
from histock.core.types import (
    AgentStreamEvent,
    BaseResponse,
    CommonResponseEvent,
    NotifyResponseEvent,
    StreamResponseEvent,
    TaskStatusEvent,
)


class SideEffectKind(Enum):
    """Kinds of side-effects requested by local event routing."""

    FAIL_TASK = "fail_task"


@dataclass
class SideEffect:
    """Action that the orchestrator should apply after routing an event."""

    kind: SideEffectKind
    reason: str | None = None


@dataclass
class RouteResult:
    """Result of routing one local agent event into frontend responses."""

    responses: list[BaseResponse]
    done: bool = False
    side_effects: list[SideEffect] = field(default_factory=list)


class AgentEventRouteContext(BaseModel):
    """Typed context required to map a local agent event to UI responses."""

    conversation_id: str
    thread_id: str
    task_id: str
    agent_name: str
    reasoning_item_id: str | None = None
    tool_calls_as_reasoning: bool = False


def route_agent_stream_event(
    response_factory: ResponseFactory,
    context: AgentEventRouteContext,
    event: AgentStreamEvent,
) -> RouteResult:
    """Convert a typed local-agent event into frontend response envelopes."""

    response_event = event.event
    if response_event == TaskStatusEvent.TASK_COMPLETED:
        return RouteResult([], done=True)

    if response_event == TaskStatusEvent.TASK_FAILED:
        message = event.content or "Agent task failed"
        return RouteResult(
            responses=[
                response_factory.task_failed(
                    conversation_id=context.conversation_id,
                    thread_id=context.thread_id,
                    task_id=context.task_id,
                    content=message,
                    agent_name=context.agent_name,
                )
            ],
            done=True,
            side_effects=[SideEffect(kind=SideEffectKind.FAIL_TASK, reason=message)],
        )

    if EventPredicates.is_tool_call(response_event):
        if context.tool_calls_as_reasoning:
            return _route_tool_call_as_reasoning(response_factory, context, event)

        tool = event.tool
        return RouteResult(
            responses=[
                response_factory.tool_call(
                    conversation_id=context.conversation_id,
                    thread_id=context.thread_id,
                    task_id=context.task_id,
                    event=response_event,
                    tool_call_id=tool.tool_call_id if tool else "unknown_tool_call_id",
                    tool_name=tool.tool_name if tool else "unknown_tool_name",
                    tool_result=_stringify_tool_result(
                        None if tool is None else tool.tool_result
                    ),
                    agent_name=context.agent_name,
                )
            ]
        )

    if EventPredicates.is_reasoning(response_event):
        return RouteResult(
            responses=[
                response_factory.reasoning(
                    conversation_id=context.conversation_id,
                    thread_id=context.thread_id,
                    task_id=context.task_id,
                    event=response_event,
                    content=event.content or "",
                    agent_name=context.agent_name,
                    item_id=context.reasoning_item_id or context.task_id,
                )
            ]
        )

    if response_event == CommonResponseEvent.COMPONENT_GENERATOR:
        component = event.component
        return RouteResult(
            responses=[
                response_factory.component_generator(
                    conversation_id=context.conversation_id,
                    thread_id=context.thread_id,
                    task_id=context.task_id,
                    content=event.content or "",
                    component_type=component.component_type if component else "unknown",
                    component_id=component.component_id if component else None,
                    agent_name=context.agent_name,
                )
            ]
        )

    if response_event in {StreamResponseEvent.MESSAGE_CHUNK, NotifyResponseEvent.MESSAGE}:
        return RouteResult(
            responses=[
                response_factory.message_response_general(
                    event=response_event,
                    conversation_id=context.conversation_id,
                    thread_id=context.thread_id,
                    task_id=context.task_id,
                    content=event.content or "",
                    agent_name=context.agent_name,
                )
            ]
        )

    return RouteResult([])


def _route_tool_call_as_reasoning(
    response_factory: ResponseFactory,
    context: AgentEventRouteContext,
    event: AgentStreamEvent,
) -> RouteResult:
    tool = event.tool
    tool_call_id = tool.tool_call_id if tool else "unknown_tool_call_id"
    tool_name = tool.tool_name if tool else "unknown_tool_name"
    tool_item_id = context.reasoning_item_id or f"reasoning-{tool_call_id}"
    is_completed = event.event == StreamResponseEvent.TOOL_CALL_COMPLETED
    return RouteResult(
        responses=[
            response_factory.reasoning(
                conversation_id=context.conversation_id,
                thread_id=context.thread_id,
                task_id=context.task_id,
                event=(
                    StreamResponseEvent.REASONING_COMPLETED
                    if is_completed
                    else StreamResponseEvent.REASONING_STARTED
                ),
                content=(
                    f"Tool {tool_name} completed."
                    if is_completed
                    else f"Calling tool: {tool_name}..."
                ),
                agent_name=context.agent_name,
                item_id=tool_item_id,
            )
        ]
    )


def _stringify_tool_result(result: Any) -> str | None:
    if result is None:
        return None
    if isinstance(result, str):
        return result
    if isinstance(result, BaseModel):
        return result.model_dump_json(exclude_none=True)
    return str(result)
