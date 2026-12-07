import logging
import re
from typing import Any

from typesafe_sdk import Choice, Noul, Score, TypeSafeError

from atguigu.agent.harness.rule.skill import SKILL_CATALOG, SkillCode
from atguigu.agent.harness.validator.errors import ValidatedAgentOutputError
from atguigu.agent.llm.adapter import get_jev_client
from atguigu.app.models.models import AgentToolCall
from atguigu.common.settings import get_settings

logger = logging.getLogger(__name__)

# Jev 不可用时的兜底：明确的转人工/投诉诉求直接转人工，宁可多转（与 Jev 阈值保守策略一致）
HANDOFF_KEYWORD_RE = re.compile(r"转人工|人工客服|投诉|举报|欺诈|骗子|气死|气人|差评")


def _fallback_need_handoff(messages: list[dict[str, Any]]) -> bool:
    if not messages:
        return False
    content = messages[-1].get("content")
    if isinstance(content, dict):
        text = str(content.get("text", ""))
    else:
        text = str(content or "")
    return HANDOFF_KEYWORD_RE.search(text) is not None


async def check_input(messages: list[dict[str, Any]]) -> tuple[bool, SkillCode | None, int, int]:
    """返回 (need_handoff, skill_code, input_tokens, output_tokens)"""
    if not get_settings().typesafe_api_key:
        logger.warning("未配置 TYPESAFE_API_KEY，跳过 Jev 前置检查")
        return _fallback_need_handoff(messages), None, 0, 0

    skill_options = {
        skill.skill_code.value: skill.description
        for skill in SKILL_CATALOG.get_skill_definitions()
    }
    skill_options["none"] = "日常礼貌寒暄、打招呼或与听书平台无关的话题"

    try:
        async with get_jev_client() as client:
            response = await client.system_one(
                state=messages,
                questions={
                    "skill": Choice(
                        instructions="用户最新问题应该加载哪个听书平台客服技能？",
                        criteria=skill_options,
                    ),
                    "anger": Score(
                        instructions="用户的情绪焦急或愤怒程度如何？",
                        criteria=[
                            "平静正常的业务咨询",
                            "有些焦急或催促",
                            "非常愤怒、投诉或强烈不满",
                        ],
                    ),
                    "handoff": Noul(
                        instructions="用户明确要求转接人工客服，或遇到严重交易/版权争议需人工介入"
                    ),
                }
            )
    except TypeSafeError:
        logger.exception("Jev 前置检查调用失败，跳过本次检查")
        return _fallback_need_handoff(messages), None, 0, 0

    skill = response.choices["skill"].choice
    anger_score = response.scores["anger"].score
    anger_confidence = response.scores["anger"].confidence
    handoff = response.nouls["handoff"].noul

    input_tokens = response.usage.input_tokens
    output_tokens = response.usage.output_tokens

    logger.info("Jev 前置检查结果: skill=%s, anger_score=%.2f, anger_confidence=%.2f, handoff=%.2f",
                skill, anger_score, anger_confidence, handoff)

    if (
            handoff >= 0.8
            or anger_score >= 1.5
            or (anger_score >= 1.0 and anger_confidence < 0.5)
    ):
        return True, None, input_tokens, output_tokens

    skill_code = None if skill == "none" else SkillCode(skill)
    return False, skill_code, input_tokens, output_tokens


async def check_output(text: str, complete_tool_calls: list[AgentToolCall]) -> None:
    """后置语义护栏：readonly（无违规写操作承诺）与 consistent（无捏造业务数据）"""
    if not get_settings().typesafe_api_key:
        logger.warning("未配置 TYPESAFE_API_KEY，跳过 Jev 后置检查")
        return

    state = {
        # 业务错误结果（如 ORDER_NOT_FOUND，data 为 null）本身是可信事实，code/message 必须给 Jev 看
        "evidence": [
            {
                "code": (call.result or {}).get("code"),
                "message": (call.result or {}).get("message"),
                "data": (call.result or {}).get("data"),
            }
            for call in complete_tool_calls
        ],
        "reply": text,
    }

    try:
        async with get_jev_client() as client:
            response = await client.system_one(
                state=state,
                questions={
                    "readonly": Noul(
                        instructions="客服回复中没有声称已经代用户完成了取消订单、办理退款或修改会员权益等写操作"
                    ),
                    "consistent": Noul(
                        instructions="若 evidence 不为空，客服回复中的业务事实与 evidence 完全一致；若 evidence 为空，客服回复仅为日常礼貌寒暄或引导，未编造任何具体业务数据"
                    ),
                }
            )
    except TypeSafeError:
        logger.exception("Jev 后置检查调用失败，跳过本次检查")
        return

    readonly = response.nouls["readonly"].noul
    consistent = response.nouls["consistent"].noul
    logger.info("Jev 后置检查结果: readonly=%.2f, consistent=%.2f", readonly, consistent)

    if readonly < 0.5:
        raise ValidatedAgentOutputError("客服只有只读查询权限，不得声称已代用户执行取消订单、退款或修改权益操作")

    if consistent < 0.5:
        raise ValidatedAgentOutputError("回复内容在语义上与工具返回结果不符，请严格依据工具结果重新回答")
