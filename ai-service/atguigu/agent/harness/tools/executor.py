import json
import time
from typing import Any, Awaitable, Callable

from langgraph.prebuilt import ToolRuntime
from pydantic import BaseModel

from atguigu.agent.harness.run.context import AgentRunContext
from atguigu.app.models.models import AgentToolCall
from atguigu.infrastructure.db import async_session_factory


class ToolResult(BaseModel):
    success: bool
    code: str
    message: str
    data: Any | None = None


class ToolExecutor:

    async def execute_tool(self,
                           runtime: ToolRuntime[AgentRunContext],
                           tool_name: str,
                           tool_arguments: dict[str, Any],
                           operate: Callable[[], Awaitable[dict[str, Any]]]) -> str:
        start_time = time.perf_counter()
        try:
            result: dict[str, Any] = await operate()
            tool_result = ToolResult.model_validate(result)
        except Exception as exc:
            tool_result = ToolResult(
                success=False,
                code="TOOL_CALL_FAILED",
                message=f"工具调用失败，暂时无法获取到可信的业务事实数据，异常原因{str(exc)}",
            )

        await self._save_tool_result(runtime.context.trace_id,
                                     runtime.tool_call_id,
                                     tool_name,
                                     tool_arguments,
                                     tool_result,
                                     start_time)

        return json.dumps(tool_result.model_dump(), ensure_ascii=False)

    async def _save_tool_result(self,
                                trace_id: str,
                                tool_call_id: str,
                                tool_name: str,
                                tool_arguments: dict[str, Any],
                                tool_result: ToolResult,
                                start_time: float) -> None:
        async with async_session_factory() as session:
            agent_tool_call = AgentToolCall(
                trace_id=trace_id,
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                arguments=tool_arguments,
                result=tool_result.model_dump(),
                success=tool_result.success,
                latency_ms=int((time.perf_counter() - start_time) * 1000),
            )
            session.add(agent_tool_call)
            await session.commit()


tool_executor = ToolExecutor()
