from typing import Annotated

from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langgraph.types import Command

from atguigu.agent.harness.rule.skill import SKILL_CATALOG
from atguigu.agent.harness.run.context import AgentRunContext
from atguigu.agent.harness.tools.executor import tool_executor
from atguigu.app.services.knowledge import search_kb
from atguigu.common.settings import get_settings
from atguigu.infrastructure.client import AudioDataClient


@tool
async def search_albums(
        query: Annotated[str, "专辑名称、演播者、题材或用户想找的内容关键词"],
        runtime: ToolRuntime[AgentRunContext],
) -> str:
    """根据关键词搜索听书平台的专辑。用户没有明确专辑编号时调用，返回专辑编号、名称、类型、简介和播放量。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    query_params = {
        "keyword": query,
        "channelId": get_settings().audio_data_channel_id,
        "searchType": "album",
        "pageSize": 5,
    }
    return await tool_executor.execute_tool(
        runtime,
        "search_albums",
        {"query": query},
        lambda: audio_client.get_json("/search", query_params=query_params),
    )


@tool
async def get_album(
        album_id: Annotated[int, "用户明确提供专辑编号或搜索结果返回的数字专辑编号，例如 1"],
        runtime: ToolRuntime[AgentRunContext],
) -> str:
    """查询一个专辑的详情：名称、类型、简介、章节数、总时长、播放量和评分。用户已明确专辑编号时调用。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    tool_arguments = {"album_id": album_id}
    return await tool_executor.execute_tool(
        runtime,
        "get_album",
        tool_arguments,
        lambda: audio_client.get_json(f"/albums/{album_id}"),
    )


@tool
async def list_orders(runtime: ToolRuntime[AgentRunContext]) -> str:
    """查询当前用户的订单列表。用户询问自己的订单但没有明确订单编号时调用。只读，不取消订单、不退款。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    return await tool_executor.execute_tool(
        runtime,
        "list_orders",
        {},
        lambda: audio_client.get_json("/orders", query_params={"pageSize": 20}),
    )


@tool
async def get_order(
        order_id: Annotated[int, "用户明确提供订单编号或订单列表返回的数字订单 ID，例如 1"],
        runtime: ToolRuntime[AgentRunContext],
) -> str:
    """查询当前用户的一条订单详情：订单号、状态、金额、购买内容、支付与退款记录。用户已明确订单编号时调用。只读。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    tool_arguments = {"order_id": order_id}
    return await tool_executor.execute_tool(
        runtime,
        "get_order",
        tool_arguments,
        lambda: audio_client.get_json(f"/orders/{order_id}"),
    )


@tool
async def list_refunds(runtime: ToolRuntime[AgentRunContext]) -> str:
    """查询当前用户的退款单列表。用户询问退款、退款进度或退款金额时调用。只读。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    return await tool_executor.execute_tool(
        runtime,
        "list_refunds",
        {},
        lambda: audio_client.get_json("/refunds", query_params={"pageSize": 20}),
    )


@tool
async def list_entitlements(runtime: ToolRuntime[AgentRunContext]) -> str:
    """查询当前用户已生效的会员与内容权益：权益名称、来源订单、有效期和状态。用户询问会员是否生效、何时到期时调用。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    return await tool_executor.execute_tool(
        runtime,
        "list_entitlements",
        {},
        lambda: audio_client.get_json("/entitlements"),
    )


@tool
async def list_vip_plans(runtime: ToolRuntime[AgentRunContext]) -> str:
    """查询听书平台在售的 VIP 会员套餐：套餐名称、会员等级、有效天数、售价和权益说明。用户咨询会员价格时调用。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    return await tool_executor.execute_tool(
        runtime,
        "list_vip_plans",
        {},
        lambda: audio_client.get_json("/vip-plans"),
    )


@tool
async def get_listening_progress(runtime: ToolRuntime[AgentRunContext]) -> str:
    """查询当前用户最近的收听进度：专辑、章节、已播放秒数和是否听完。用户询问上次听到哪里时调用。"""

    audio_client = AudioDataClient(user_id=runtime.context.user_id)
    return await tool_executor.execute_tool(
        runtime,
        "get_listening_progress",
        {},
        lambda: audio_client.get_json("/listening-progress", query_params={"pageSize": 10}),
    )


@tool
async def search_knowledge(
        query: Annotated[str, "需要查询的平台规则、退款政策或会员服务说明"],
        runtime: ToolRuntime[AgentRunContext],
) -> str:
    """查询听书平台知识内容，例如退款规则、会员服务条款、常见问题说明。不用于查询订单、专辑等实时业务数据。"""

    return await tool_executor.execute_tool(
        runtime,
        "search_knowledge",
        {"query": query},
        lambda: search_kb(query),
    )


@tool
async def load_skill(
        skill_code: Annotated[str, "用户当前问题最相关的领域码"],
        runtime: ToolRuntime[AgentRunContext],
) -> Command:
    """加载用户问题对应的客服领域技能。问题属于某个领域或切换领域时调用，加载后返回该领域的处理指引。"""

    skill_definition = SKILL_CATALOG.get_skill_definition(skill_code)
    skill_guidance = "\n".join(
        f"{index}. {guidance}" for index, guidance in enumerate(skill_definition.guidance, start=1)
    )
    return Command(
        update={
            "skill_code": skill_code,
            "messages": [ToolMessage(
                content=f"已经加载领域技能{skill_code}，该领域的处理规则是：{skill_guidance}",
                tool_call_id=runtime.tool_call_id,
            )],
        }
    )
