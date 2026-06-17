from typing import Any

from histock.core.types import AgentDependencies


def build_ctx_from_dep(
    dep: AgentDependencies | dict[str, Any] | None,
) -> dict[str, str] | None:
    dependencies = AgentDependencies.from_mapping(dep)
    if not dep and not dependencies.language and not dependencies.timezone:
        return None

    context = {}
    lang_ctx = _build_lang_ctx_from_dep(dependencies)
    if lang_ctx:
        context["compose_answer_hint"] = lang_ctx

    return context


def _build_lang_ctx_from_dep(
    dependencies: AgentDependencies | dict[str, Any] | None,
) -> str | None:
    dependencies = AgentDependencies.from_mapping(dependencies)
    if not dependencies.language and not dependencies.timezone:
        return None

    user_lang = dependencies.language
    user_tz = dependencies.timezone

    parts = []
    parts.append(
        "When composing your answer, consider the user's language and timezone:"
    )
    if user_lang:
        parts.append(
            f"- Preferred language: {user_lang}. Choose user's query language if different."
        )
    else:
        parts.append(
            "- Preferred language: not set. Infer the user's language from their query and respond in that language."
        )

    if user_tz:
        parts.append(
            f"- Timezone: {user_tz} (use this to interpret or present times/dates)"
        )
    else:
        parts.append(
            "- Timezone: not set. Do NOT ask the user for their timezone unless absolutely necessary. Instead, infer timezone from context (locale, timestamps, phrasing) when possible; if you cannot reasonably infer it, default to UTC when presenting absolute times."
        )

    return "\n".join(parts)
