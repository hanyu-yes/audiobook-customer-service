from langchain.agents import create_agent
from langchain.agents.middleware import ModelFallbackMiddleware

from atguigu.agent.harness.middleware.scope import SkillScopeMiddleware
from atguigu.agent.harness.run.context import AgentRunContext, AgentRunState
from atguigu.agent.harness.tools.catelog import TOOL_CATALOG
from atguigu.agent.llm.adapter import get_deepseek_model_client, get_qwen_model_client
from atguigu.agent.llm.output import AgentOutput
from atguigu.agent.llm.prompt import get_system_prompt


def create_ai_agent():
    return create_agent(
        system_prompt=get_system_prompt(),
        model=get_deepseek_model_client(),
        tools=TOOL_CATALOG.get_agent_tools(),
        middleware=[SkillScopeMiddleware(), ModelFallbackMiddleware(get_qwen_model_client())],
        context_schema=AgentRunContext,
        state_schema=AgentRunState,
        response_format=AgentOutput,
    )
