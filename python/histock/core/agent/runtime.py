"""Local in-process agent registry and runtime.

This module is the local-first replacement boundary for the old A2A default
path. It still reads the existing agent card JSON files as configuration, but
execution happens by directly instantiating and streaming from local
``BaseAgent`` classes.
"""

from __future__ import annotations

import importlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, AsyncGenerator, Optional, Type

from pydantic import BaseModel, Field

from histock.core.types import (
    AgentDependencies,
    AgentStreamEvent,
    BaseAgent,
)
from histock.utils import get_agent_card_path

AGENT_METADATA_CLASS_KEY = "local_agent_class"


class LocalAgentSkill(BaseModel):
    """Planner-facing description of one local agent skill."""

    id: str
    name: str
    description: str = ""
    examples: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class LocalAgentSpec(BaseModel):
    """Typed local agent configuration loaded from agent card JSON."""

    name: str
    display_name: str | None = None
    description: str = ""
    class_spec: str
    enabled: bool = True
    hidden: bool = False
    planner_passthrough: bool = False
    skills: list[LocalAgentSkill] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_prompt(self) -> str:
        """Return an LLM-friendly description for planning."""

        parts = [f"# Agent: {self.name}\n", f"**Description:** {self.description}\n"]
        if self.skills:
            parts.append("## Available Skills\n")
            for index, skill in enumerate(self.skills, 1):
                parts.append(f"### {index}. {skill.name} (`{skill.id}`)\n")
                if skill.description:
                    parts.append(f"**Description:** {skill.description}\n")
                if skill.examples:
                    parts.append("**Examples:**")
                    parts.extend(f"- {example}" for example in skill.examples)
                    parts.append("")
                if skill.tags:
                    tags = ", ".join(f"`{tag}`" for tag in skill.tags)
                    parts.append(f"**Tags:** {tags}\n")
        return "\n".join(parts).strip()


class AgentRunContext(BaseModel):
    """Typed execution context passed to local agents."""

    conversation_id: str
    thread_id: str
    task_id: str
    user_id: str
    dependencies: AgentDependencies = Field(default_factory=AgentDependencies)


class AgentRunInput(BaseModel):
    """Typed local agent invocation payload."""

    query: str
    agent_name: str
    context: AgentRunContext


class AgentRunResult(BaseModel):
    """Typed terminal result for a local agent run."""

    agent_name: str
    task_id: str
    completed: bool = True
    error: str | None = None


def _resolve_agent_class(class_spec: str) -> Type[BaseAgent]:
    module_path, class_name = class_spec.split(":", 1)
    module = importlib.import_module(module_path)
    agent_cls = getattr(module, class_name)
    if not issubclass(agent_cls, BaseAgent):
        raise TypeError(f"{class_spec} is not a BaseAgent subclass")
    return agent_cls


class LocalAgentRegistry:
    """Registry for local, in-process agents."""

    def __init__(self, agent_card_dir: str | Path | None = None) -> None:
        self.agent_card_dir = Path(agent_card_dir or get_agent_card_path())
        self._specs: dict[str, LocalAgentSpec] = {}
        self._loaded = False

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self.agent_card_dir.exists():
            return

        for json_file in self.agent_card_dir.glob("*.json"):
            try:
                raw = json.loads(json_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue

            if not isinstance(raw, dict) or not raw.get("enabled", True):
                continue

            metadata = raw.get("metadata")
            metadata = metadata if isinstance(metadata, dict) else {}
            class_spec = metadata.get(AGENT_METADATA_CLASS_KEY)
            if not isinstance(class_spec, str) or not class_spec:
                continue

            name = raw.get("name")
            if not isinstance(name, str) or not name:
                continue

            skills = [
                LocalAgentSkill.model_validate(skill)
                for skill in raw.get("skills", [])
                if isinstance(skill, dict)
            ]
            self._specs[name] = LocalAgentSpec(
                name=name,
                display_name=raw.get("display_name"),
                description=raw.get("description", ""),
                class_spec=class_spec,
                enabled=bool(raw.get("enabled", True)),
                hidden=bool(metadata.get("hidden", False)),
                planner_passthrough=bool(metadata.get("planner_passthrough", False)),
                skills=skills,
                metadata=metadata,
            )

    def get(self, agent_name: str) -> Optional[LocalAgentSpec]:
        self._load()
        return self._specs.get(agent_name)

    def list(self) -> list[LocalAgentSpec]:
        self._load()
        return list(self._specs.values())

    def planable(self) -> dict[str, LocalAgentSpec]:
        self._load()
        return {
            name: spec
            for name, spec in self._specs.items()
            if not spec.hidden and not spec.planner_passthrough
        }

    def is_planner_passthrough(self, agent_name: str) -> bool:
        spec = self.get(agent_name)
        return bool(spec and spec.planner_passthrough)


class LocalAgentRuntime:
    """Instantiate and execute local agents in-process."""

    def __init__(self, registry: LocalAgentRegistry | None = None) -> None:
        self.registry = registry or get_local_agent_registry()
        self._instances: dict[str, BaseAgent] = {}

    def get_agent(self, agent_name: str) -> BaseAgent:
        if agent_name in self._instances:
            return self._instances[agent_name]

        spec = self.registry.get(agent_name)
        if spec is None:
            raise ValueError(f"Local agent '{agent_name}' is not registered")

        agent_cls = _resolve_agent_class(spec.class_spec)
        instance = agent_cls()
        self._instances[agent_name] = instance
        return instance

    def can_run(self, agent_name: str) -> bool:
        return self.registry.get(agent_name) is not None

    async def stream(
        self, run_input: AgentRunInput
    ) -> AsyncGenerator[AgentStreamEvent, None]:
        agent = self.get_agent(run_input.agent_name)
        async for response in agent.stream(
            run_input.query,
            run_input.context.conversation_id,
            run_input.context.task_id,
            run_input.context.dependencies,
        ):
            if isinstance(response, AgentStreamEvent):
                yield response
            elif isinstance(response, dict):
                yield AgentStreamEvent(
                    event="task_failed",
                    content=str(response.get("content") or response),
                )
            else:
                yield AgentStreamEvent(event="message_chunk", content=str(response))

@lru_cache(maxsize=1)
def get_local_agent_registry() -> LocalAgentRegistry:
    return LocalAgentRegistry()


@lru_cache(maxsize=1)
def get_local_agent_runtime() -> LocalAgentRuntime:
    return LocalAgentRuntime(get_local_agent_registry())
