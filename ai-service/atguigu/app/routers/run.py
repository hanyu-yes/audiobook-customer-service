import json
from typing import Annotated, Any

from fastapi import Depends, APIRouter, Request
from fastapi.responses import StreamingResponse

from atguigu.agent.harness.run.execute import AgentExecute
from atguigu.app.dependencies import UserDep, AgentExecuteDep, require_internal_service
from atguigu.app.schemas import AgentRunRequest

router = APIRouter(tags=["AI Service 运行路由"])


@router.post("/internal/v1/agent/runs")
async def start_run_endpoint(
    payload: AgentRunRequest,
    current_user: UserDep,
    _: Annotated[None, Depends(require_internal_service)],
    agent_executor: AgentExecuteDep,
) -> dict[str, Any]:
    return await agent_executor.start_run(payload, current_user)


@router.post("/internal/v1/agent/runs/stream")
async def start_run_stream_endpoint(
    payload: AgentRunRequest,
    current_user: UserDep,
    _: Annotated[None, Depends(require_internal_service)],
    request: Request,
) -> StreamingResponse:
    agent = request.app.state.agent

    async def event_source():
        agent_executor = AgentExecute(agent=agent)
        async for event in agent_executor.start_run_stream(payload, current_user):
            event_type = event.pop("type")
            yield f"event: {event_type}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
