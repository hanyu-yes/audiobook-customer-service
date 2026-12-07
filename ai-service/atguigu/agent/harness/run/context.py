import json
from dataclasses import dataclass
from typing import Any, NotRequired

from langchain.agents import AgentState
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage

from atguigu.agent.harness.rule.skill import SkillCode, SKILL_CATALOG
from atguigu.app.schemas import AgentRunRequest
from atguigu.common.settings import get_settings


@dataclass(frozen=True, slots=True)
class AgentRunContext:
    user_id: str
    trace_id: str


class AgentRunState(AgentState):
    skill_code: NotRequired[str]


def build_message_context(payload: AgentRunRequest, skill_code: SkillCode | None = None) -> list[BaseMessage]:
    history: list[dict[str, Any]] = _build_history_messages(payload.history)
    final_messages: list[BaseMessage] = [
        HumanMessage(content=_format_message(message))
        if message['role'] == "USER" else
        AIMessage(content=_format_message(message))
        for message in history
    ]
    message_content = _build_current_messages(payload.message)
    final_messages.append(HumanMessage(content=message_content))
    if skill_code is not None:
        skill_definition = SKILL_CATALOG.get_skill_definition(skill_code)
        skill_guidance = "\n".join(f"- {guidance}" for guidance in skill_definition.guidance)
        final_messages.append(
            SystemMessage(content=f"已经成功加载技能{skill_code}，请遵循以下规则:{skill_guidance}")
        )
    return final_messages


def _build_history_messages(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    settings = get_settings()
    candidate_history_messages = history[-settings.history_message_limit:]
    total_usage = 0
    messages = []
    for message in reversed(candidate_history_messages):
        message_content = _format_message(message)
        message_len = len(message_content)
        if message_len + total_usage > settings.history_character_budget:
            break
        messages.append(message)
        total_usage += message_len
    messages.reverse()

    user_role_index = next((index for index, message in enumerate(messages) if message['role'] == "USER"), None)
    return messages[user_role_index:] if user_role_index is not None else messages


def _format_message(message: dict[str, Any]) -> str:
    if message['type'] == "text":
        return message['content'].get('text')
    object_message_content = message['content']
    return "该消息类型是一个对象结构:\n" + json.dumps(object_message_content, indent=2, ensure_ascii=False)


def _build_current_messages(turn_messages: list[dict[str, Any]]) -> str:
    messages_content = [_format_message(message) for message in turn_messages]
    if len(messages_content) == 1:
        return messages_content[0]
    items = "\n".join([f"{index}.{content}" for index, content in enumerate(messages_content, start=1)])
    return "当前用户发送了多条消息，请您作为一个整体来理解\n\n" + items
