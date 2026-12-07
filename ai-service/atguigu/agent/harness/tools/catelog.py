from enum import StrEnum

from langchain.tools import BaseTool

from atguigu.agent.harness.tools.definitions import (
    get_album,
    get_listening_progress,
    get_order,
    list_entitlements,
    list_orders,
    list_refunds,
    list_vip_plans,
    load_skill,
    search_albums,
    search_knowledge,
)


class ToolCategory(StrEnum):
    BUSINESS = "BUSINESS"
    KNOWLEDGE = "KNOWLEDGE"
    GUIDANCE = "GUIDANCE"


class ToolCatalog:

    def __init__(self, tools: list[tuple[BaseTool, ToolCategory]]):
        self.tools = [tool for tool, _ in tools]
        self.tool_category = {tool.name: category for tool, category in tools}

    def get_agent_tools(self) -> list[BaseTool]:
        return self.tools

    def get_tool_category(self, tool_name: str) -> ToolCategory:
        return self.tool_category[tool_name]


TOOL_CATALOG = ToolCatalog(
    tools=[
        (search_albums, ToolCategory.BUSINESS),
        (get_album, ToolCategory.BUSINESS),
        (list_orders, ToolCategory.BUSINESS),
        (get_order, ToolCategory.BUSINESS),
        (list_refunds, ToolCategory.BUSINESS),
        (list_entitlements, ToolCategory.BUSINESS),
        (list_vip_plans, ToolCategory.BUSINESS),
        (get_listening_progress, ToolCategory.BUSINESS),
        (search_knowledge, ToolCategory.KNOWLEDGE),
        (load_skill, ToolCategory.GUIDANCE),
    ]
)
