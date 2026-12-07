from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.agent.harness.tools.catelog import TOOL_CATALOG, ToolCategory
from atguigu.agent.harness.validator.action import validate_action
from atguigu.agent.harness.validator.answer import validate_answer
from atguigu.agent.harness.validator.errors import ValidatedAgentOutputError
from atguigu.agent.harness.validator.jev import check_output
from atguigu.agent.llm.output import AgentOutput
from atguigu.app.models.enums import ReplyType
from atguigu.app.models.models import AgentToolCall

BUSINESS_FAILURE_MESSAGE = "暂时无法查询到可靠的专辑、订单、退款、权益或收听进度信息，请您稍后重试，或直接发送“转人工”由人工客服为您处理。"

ORDER_STATUS_LABELS = {
    "created": "待支付",
    "paying": "支付中",
    "paid": "已支付",
    "cancelled": "已取消",
    "refunding": "退款中",
    "refunded": "已退款",
    "closed": "已关闭",
}


class Validator:
    """
    主校验器
    目的：1. 保证用户的读操作看到的结果可信；2. 保证用户的写操作去到的位置准确。
    校验成功 → 构建五个字段的字典返回；校验失败 → 抛 ValidatedAgentOutputError，让 Agent 纠错重试。
    """

    def __init__(self, session: AsyncSession):
        self._session = session

    async def validate_agent_output(self,
                                    agent_output: AgentOutput,
                                    trace_id: str,
                                    skill_code: str | None = None
                                    ) -> dict[str, Any]:

        # 1. 回复类型
        reply_type = agent_output.reply_type

        # 2. 本轮的工具调用记录（校验的证据）
        stmt = select(AgentToolCall).where(AgentToolCall.trace_id == trace_id).order_by(AgentToolCall.created_at)
        tool_call_records = list((await self._session.scalars(stmt)).all())

        # 3. 按回复类型分流
        # 3.1 直接回答
        if reply_type == ReplyType.ANSWER:
            # ① 技能-工具闭环：加载了技能却一次工具都没调，不允许直接回答
            if skill_code is not None and not tool_call_records:
                raise ValidatedAgentOutputError(
                    f"已加载技能{skill_code}，但是没有调用工具查询获取回复结果，请调用工具查询")

            # ② 只保留业务类工具
            bs_tool_calls = [
                tool_call_record for tool_call_record in tool_call_records
                if TOOL_CATALOG.get_tool_category(tool_call_record.tool_name) == ToolCategory.BUSINESS
            ]

            # ③ 只有知识检索/技能加载等非业务工具，直接放行
            if tool_call_records and not bs_tool_calls:
                return build_result(ReplyType.ANSWER, text=agent_output.text)

            # ④ 过滤掉真正调用失败的业务工具（success=false 也分两种情况：查无数据 / 调用失败）
            successful_bs_tool_calls = [
                bs_tool_call for bs_tool_call in bs_tool_calls
                if bs_tool_call.result['code'] != "TOOL_CALL_FAILED"
            ]

            # ⑤ 业务工具全部失败 → 主动降级为兜底文案
            if bs_tool_calls and not successful_bs_tool_calls:
                return build_result(ReplyType.DECLINE, text=BUSINESS_FAILURE_MESSAGE)

            # ⑥ 事实校验（读）
            validate_answer(agent_output.text, successful_bs_tool_calls)

            # ⑦ 语义护栏校验（Jev）
            await check_output(agent_output.text, successful_bs_tool_calls)

            # ⑧ 动作校验（写）
            page_action = validate_action(agent_output.page_action, successful_bs_tool_calls)

            # ⑨ 返回
            return build_result(ReplyType.ANSWER, text=agent_output.text, page_action=page_action)

        # 3.2 转人工：只校验摘要是否存在
        if reply_type == ReplyType.REQUEST_HANDOFF:
            if agent_output.handoff_summary is None:
                raise ValidatedAgentOutputError("请求转人工必须提供 handoff_summary")

            return build_result(ReplyType.REQUEST_HANDOFF, agent_output.text,
                                handoff_summary=agent_output.handoff_summary)

        # 3.3 意图澄清：构建订单选择卡
        if reply_type == ReplyType.CLARIFY:
            choices = _build_clarify_choices(tool_call_records)
            return build_result(ReplyType.CLARIFY, text=agent_output.text, choices=choices)

        # 3.4 拒绝（兜底文案）
        return build_result(ReplyType.DECLINE, agent_output.text)


def _build_clarify_choices(tool_calls: list[AgentToolCall]) -> list[dict[str, Any]] | None:
    for tool_call in tool_calls:
        if tool_call.tool_name == "list_orders" and tool_call.success is True:
            return [
                {
                    "object_type": "order",
                    "object_id": order["orderId"],
                    "label": f"{order['orderNo']} · {order.get('firstItemName', '')}",
                    "description": f"¥{order['payableAmount']} · {ORDER_STATUS_LABELS.get(order['orderStatus'], order['orderStatus'])}",
                }
                for order in tool_call.result['data']['list'][:5]
            ]
    return None


def build_result(reply_type: ReplyType,
                 text: str,
                 *,
                 handoff_summary: str | None = None,
                 choices: list[dict[str, Any]] | None = None,
                 page_action: dict[str, Any] | None = None
                 ) -> dict[str, Any]:
    """
    职责：把 AgentOutput 转成 customer-service 需要的五字段字典
    """
    return {
        "reply_type": reply_type,
        "text": text,
        "summary": handoff_summary,
        "choices": choices,
        "page_action": page_action,
    }
