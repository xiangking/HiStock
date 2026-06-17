from __future__ import annotations

from typing import Optional

from histock.core.types import (
    AgentComponentResult,
    AgentStreamEvent,
    AgentToolResult,
    CommonResponseEvent,
    NotifyResponseEvent,
    StreamResponseEvent,
    TaskStatusEvent,
)


class _StreamResponseNamespace:
    """Factory methods for streaming responses.

    Provides convenient methods to create typed AgentStreamEvent instances for
    different types of streaming events like message chunks, tool calls, etc.
    """

    def message_chunk(self, content: str) -> AgentStreamEvent:
        """Create a message chunk response.

        Args:
            content: The message content chunk

        Returns:
            AgentStreamEvent with MESSAGE_CHUNK event
        """
        return AgentStreamEvent(
            event=StreamResponseEvent.MESSAGE_CHUNK,
            content=content,
        )

    def tool_call_started(self, tool_call_id: str, tool_name: str) -> AgentStreamEvent:
        """Create a tool call started response.

        Args:
            tool_call_id: Unique identifier for the tool call
            tool_name: Name of the tool being called

        Returns:
            AgentStreamEvent with TOOL_CALL_STARTED event
        """
        return AgentStreamEvent(
            event=StreamResponseEvent.TOOL_CALL_STARTED,
            tool=AgentToolResult(
                tool_call_id=tool_call_id,
                tool_name=tool_name,
            ),
        )

    def tool_call_completed(
        self,
        tool_result: object,
        tool_call_id: str,
        tool_name: str,
    ) -> AgentStreamEvent:
        """Create a tool call completed response.

        Args:
            tool_result: The result of the tool execution
            tool_call_id: Unique identifier for the tool call
            tool_name: Name of the tool that was called

        Returns:
            AgentStreamEvent with TOOL_CALL_COMPLETED event
        """
        return AgentStreamEvent(
            event=StreamResponseEvent.TOOL_CALL_COMPLETED,
            tool=AgentToolResult(
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                tool_result=tool_result,
            ),
        )

    def component_generator(
        self, content: str, component_type: str, component_id: Optional[str] = None
    ) -> AgentStreamEvent:
        """Create a component generator response.

        Args:
            content: The component content
            component_type: Type of the component being generated
            component_id: Optional stable component ID for replace behavior.
                         If provided, this will override the auto-generated item_id,
                         allowing the frontend to replace components with the same ID.

        Returns:
            AgentStreamEvent with COMPONENT_GENERATOR event.

        Note:
            The runtime can still normalize legacy component metadata, but new
            code should prefer this typed component payload.
        """
        return AgentStreamEvent(
            event=CommonResponseEvent.COMPONENT_GENERATOR,
            content=content,
            component=AgentComponentResult(
                component_type=component_type,
                component_id=component_id,
            ),
        )

    def done(self, content: Optional[str] = None) -> AgentStreamEvent:
        """Create a task completed response.

        Args:
            content: Optional completion message

        Returns:
            AgentStreamEvent with TASK_COMPLETED event
        """
        return AgentStreamEvent(
            content=content,
            event=TaskStatusEvent.TASK_COMPLETED,
        )

    def failed(self, content: Optional[str] = None) -> AgentStreamEvent:
        """Create a task failed response.

        Args:
            content: Optional error message

        Returns:
            AgentStreamEvent with TASK_FAILED event
        """
        return AgentStreamEvent(
            content=content,
            event=TaskStatusEvent.TASK_FAILED,
        )


streaming = _StreamResponseNamespace()


class _NotifyResponseNamespace:
    """Factory methods for notify responses.

    Provides convenient methods to create AgentStreamEvent instances for
    different types of notification events.
    """

    def message(self, content: str) -> AgentStreamEvent:
        """Create a notification message response.

        Args:
            content: The notification content

        Returns:
            AgentStreamEvent with MESSAGE event
        """
        return AgentStreamEvent(
            content=content,
            event=NotifyResponseEvent.MESSAGE,
        )

    def component_generator(
        self, content: str, component_type: str, component_id: Optional[str] = None
    ) -> AgentStreamEvent:
        """Create a component generator response for notifications.

        Args:
            content: The component content
            component_type: Type of the component being generated
            component_id: Optional stable component ID for replace behavior.
                         If provided, this will override the auto-generated item_id,
                         allowing the frontend to replace components with the same ID.

        Returns:
            AgentStreamEvent with COMPONENT_GENERATOR event
        """
        return AgentStreamEvent(
            event=CommonResponseEvent.COMPONENT_GENERATOR,
            content=content,
            component=AgentComponentResult(
                component_type=component_type,
                component_id=component_id,
            ),
        )

    def done(self, content: Optional[str] = None) -> AgentStreamEvent:
        """Create a task completed notification response.

        Args:
            content: Optional completion message

        Returns:
            AgentStreamEvent with TASK_COMPLETED event
        """
        return AgentStreamEvent(
            content=content,
            event=TaskStatusEvent.TASK_COMPLETED,
        )

    def failed(self, content: Optional[str] = None) -> AgentStreamEvent:
        """Create a task failed notification response.

        Args:
            content: Optional error message

        Returns:
            AgentStreamEvent with TASK_FAILED event
        """
        return AgentStreamEvent(
            content=content,
            event=TaskStatusEvent.TASK_FAILED,
        )


notification = _NotifyResponseNamespace()


class EventPredicates:
    """Utilities to classify response event types.

    These mirror the helper predicates previously defined in decorator.py
    and centralize them next to response event definitions.
    """

    @staticmethod
    def is_task_completed(response_event) -> bool:
        """Check if the response type indicates task completion.

        Args:
            response_type: The response event type to check

        Returns:
            True if the event indicates task completion
        """
        return response_event in {
            TaskStatusEvent.TASK_COMPLETED,
        }

    @staticmethod
    def is_task_failed(response_event) -> bool:
        """Check if the response type indicates task failure.

        Args:
            response_type: The response event type to check

        Returns:
            True if the event indicates task failure
        """
        return response_event in {
            TaskStatusEvent.TASK_FAILED,
        }

    @staticmethod
    def is_tool_call(response_event) -> bool:
        """Check if the response type indicates a tool call event.

        Args:
            response_type: The response event type to check

        Returns:
            True if the event is related to tool calls
        """
        return response_event in {
            StreamResponseEvent.TOOL_CALL_STARTED,
            StreamResponseEvent.TOOL_CALL_COMPLETED,
        }

    @staticmethod
    def is_reasoning(response_event) -> bool:
        """Check if the response type indicates a reasoning event.

        Args:
            response_type: The response event type to check

        Returns:
            True if the event is related to reasoning
        """
        return response_event in {
            StreamResponseEvent.REASONING_STARTED,
            StreamResponseEvent.REASONING,
            StreamResponseEvent.REASONING_COMPLETED,
        }

    @staticmethod
    def is_message(response_event) -> bool:
        """Check if the response type indicates a message event.

        Args:
            response_type: The response event type to check

        Returns:
            True if the event is a message-related event
        """
        return response_event in {
            StreamResponseEvent.MESSAGE_CHUNK,
            NotifyResponseEvent.MESSAGE,
        }


__all__ = [
    "streaming",
    "notification",
    "EventPredicates",
]
