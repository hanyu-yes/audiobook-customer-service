from typing import Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse

from atguigu.agent.harness.rule.skill import SKILL_CATALOG
from atguigu.agent.harness.run.context import AgentRunContext
from atguigu.agent.llm.output import AgentOutput


class SkillScopeMiddleware(AgentMiddleware[AgentRunContext, AgentOutput]):

    async def awrap_model_call(
        self,
        request: ModelRequest[AgentRunContext],
        handler: Callable[[ModelRequest[AgentRunContext]], Awaitable[ModelResponse[AgentOutput]]],
    ) -> ModelResponse[AgentOutput]:
        # 知识检索是跨域只读工具，任何技能下都保留，规则类问题不必先切到政策技能
        allow_tool_name = ["load_skill", "search_knowledge"]

        skill_code = request.state.get("skill_code")
        if skill_code is not None:
            skill_definition = SKILL_CATALOG.get_skill_definition(skill_code)
            allow_tool_name.extend(skill_definition.tools)

        allow_tool = [agent_tool for agent_tool in request.tools if agent_tool.name in allow_tool_name]

        return await handler(request.override(tools=allow_tool, model_settings={"parallel_tool_calls": False}))
