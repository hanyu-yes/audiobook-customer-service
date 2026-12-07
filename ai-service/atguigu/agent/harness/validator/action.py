from typing import Any

from atguigu.agent.harness.rule.action import ACTION_CATALOG, ActionCode
from atguigu.agent.harness.validator.errors import ValidatedAgentOutputError
from atguigu.agent.llm.output import PageAction
from atguigu.app.models.models import AgentToolCall


def validate_action(page_action: PageAction | None,
                    successful_bs_tool_calls: list[AgentToolCall]) -> dict[str, Any] | None:
    """
    职责：校验写操作
    """

    if page_action is None:
        return None

    action_code = page_action.action_code

    # 1. 行动码必须在页面白名单内
    action_definition = ACTION_CATALOG.get_action_definition(action_code)
    if action_definition is None:
        raise ValidatedAgentOutputError(f"生成的行动码{action_code}，不在可用的页面动作允许范围之内")

    # 2. 订单必须被 get_order 工具成功确认过
    normalized_resource_id = page_action.resource_id.strip()
    order_data = _validate_get_order(normalized_resource_id, successful_bs_tool_calls)

    # 3. 订单当前状态是否允许该行动码
    order_status = order_data["order"]["orderStatus"]
    _validate_action_code_order_status(action_code, order_status, normalized_resource_id)

    # 4. 生成操作按钮信息
    return action_definition.build_page(normalized_resource_id)


def _validate_get_order(normalized_resource_id: str,
                        successful_bs_tool_calls: list[AgentToolCall]) -> dict[str, Any]:
    """
    职责：确认工具调用记录中存在成功的 get_order 调用
    """

    for tool_call in successful_bs_tool_calls:
        if tool_call.tool_name == "get_order" \
                and str(tool_call.arguments.get("order_id")) == normalized_resource_id \
                and tool_call.success is True:
            return tool_call.result['data']

    raise ValidatedAgentOutputError(
        f"页面动作引用的订单未经 get_order 工具成功确认：{normalized_resource_id}"
    )


def _validate_action_code_order_status(action_code: ActionCode,
                                       order_status: str,
                                       normalized_resource_id: str) -> None:
    action_order_status_mapping = {
        ActionCode.CANCEL_ORDER: ("created", "paying"),
        ActionCode.APPLY_REFUND: ("paid",),
    }

    if order_status not in action_order_status_mapping[action_code]:
        raise ValidatedAgentOutputError(
            f"订单 {normalized_resource_id} 当前状态为 {order_status}，不支持生成 {action_code} 页面跳转动作"
        )
