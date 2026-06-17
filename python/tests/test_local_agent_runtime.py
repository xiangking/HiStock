import pytest

from histock.core.agent.responses import streaming
from histock.core.agent.runtime import (
    AgentRunContext,
    AgentRunInput,
    LocalAgentRegistry,
    LocalAgentRuntime,
)
from histock.core.event.factory import ResponseFactory
from histock.core.event.router import (
    AgentEventRouteContext,
    SideEffectKind,
    route_agent_stream_event,
)
from histock.core.types import (
    AgentDependencies,
    AgentStreamEvent,
    AgentToolResult,
    CommonResponseEvent,
    StreamResponseEvent,
    TaskStatusEvent,
)


def test_local_agent_registry_loads_configured_agents():
    registry = LocalAgentRegistry()

    agents = {spec.name: spec for spec in registry.list()}

    assert {"FactorAgent", "NewsAgent", "ResearchAgent"} <= set(agents)
    assert agents["NewsAgent"].class_spec == "histock.agents.news_agent.core:NewsAgent"
    assert "Real-time news search" in agents["NewsAgent"].to_prompt()


def test_agent_dependencies_normalize_legacy_model_config_key():
    dependencies = AgentDependencies.from_mapping(
        {
            "language": "zh-CN",
            "timezone": "Asia/Shanghai",
            "model_config": {"provider": "openai", "model_id": "gpt-test"},
            "custom_flag": True,
        }
    )

    assert dependencies.language == "zh-CN"
    assert dependencies.timezone == "Asia/Shanghai"
    assert dependencies.llm_config == {
        "provider": "openai",
        "model_id": "gpt-test",
    }
    assert dependencies.extra == {"custom_flag": True}
    assert dependencies.to_agent_dict()["model_config"] == dependencies.llm_config
    assert dependencies.to_agent_dict()["custom_flag"] is True


@pytest.mark.asyncio
async def test_local_agent_runtime_streams_typed_agent_events():
    class FakeAgent:
        async def stream(self, query, conversation_id, task_id, dependencies=None):
            yield streaming.message_chunk(f"{query}:{conversation_id}:{task_id}")
            yield streaming.tool_call_started("tool-1", "lookup")
            yield streaming.tool_call_completed({"ok": True}, "tool-1", "lookup")
            yield streaming.component_generator("{}", "report", "component-1")
            yield streaming.done()

    class FakeRegistry:
        def get(self, agent_name):
            return object()

    runtime = LocalAgentRuntime(FakeRegistry())
    runtime._instances["FakeAgent"] = FakeAgent()

    events = [
        event
        async for event in runtime.stream(
            AgentRunInput(
                query="hello",
                agent_name="FakeAgent",
                context=AgentRunContext(
                    conversation_id="conversation-1",
                    thread_id="thread-1",
                    task_id="task-1",
                    user_id="user-1",
                    dependencies={"x": 1},
                ),
            )
        )
    ]

    assert all(isinstance(event, AgentStreamEvent) for event in events)
    assert events[0].event == StreamResponseEvent.MESSAGE_CHUNK
    assert events[0].content == "hello:conversation-1:task-1"
    assert events[1].tool.tool_call_id == "tool-1"
    assert events[1].tool.tool_name == "lookup"
    assert events[2].tool.tool_result == {"ok": True}
    assert events[3].event == CommonResponseEvent.COMPONENT_GENERATOR
    assert events[3].component.component_type == "report"
    assert events[3].component.component_id == "component-1"
    assert events[4].event == TaskStatusEvent.TASK_COMPLETED


def test_route_agent_stream_event_maps_typed_tool_component_and_failure():
    factory = ResponseFactory()
    context = AgentEventRouteContext(
        conversation_id="conversation-1",
        thread_id="thread-1",
        task_id="task-1",
        agent_name="Agent",
    )

    tool_result = route_agent_stream_event(
        factory,
        context,
        streaming.tool_call_completed({"ok": True}, "tool-1", "lookup"),
    )
    component_result = route_agent_stream_event(
        factory,
        context,
        streaming.component_generator("{}", "report", "component-1"),
    )
    failure_result = route_agent_stream_event(
        factory,
        context,
        streaming.failed("boom"),
    )

    assert tool_result.responses[0].event == StreamResponseEvent.TOOL_CALL_COMPLETED
    assert tool_result.responses[0].data.payload.tool_call_id == "tool-1"
    assert "{'ok': True}" in tool_result.responses[0].data.payload.tool_result
    assert component_result.responses[0].event == CommonResponseEvent.COMPONENT_GENERATOR
    assert component_result.responses[0].data.item_id == "component-1"
    assert failure_result.done is True
    assert failure_result.responses[0].event == TaskStatusEvent.TASK_FAILED
    assert failure_result.side_effects[0].kind == SideEffectKind.FAIL_TASK


def test_route_agent_stream_event_can_show_tool_calls_as_reasoning():
    context = AgentEventRouteContext(
        conversation_id="conversation-1",
        thread_id="thread-1",
        task_id="task-1",
        agent_name="Master",
        reasoning_item_id="reasoning-tool-1",
        tool_calls_as_reasoning=True,
    )
    event = AgentStreamEvent(
        event=StreamResponseEvent.TOOL_CALL_STARTED,
        tool=AgentToolResult(tool_call_id="tool-1", tool_name="lookup"),
    )

    result = route_agent_stream_event(ResponseFactory(), context, event)

    assert result.responses[0].event == StreamResponseEvent.REASONING_STARTED
    assert result.responses[0].data.item_id == "reasoning-tool-1"
    assert "lookup" in result.responses[0].data.payload.content
