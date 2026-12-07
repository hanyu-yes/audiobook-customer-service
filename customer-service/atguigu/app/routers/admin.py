from typing import Any

from fastapi import APIRouter, status

from atguigu.app.dependencies import AdminServiceDep, StaffRoleDep, AdminRoleDep
from atguigu.app.schemas import ReplyRequest

router = APIRouter(prefix="/api/v1", tags=["人工客服工作台对应的路由"])


@router.get("/handoffs", description="查询有效状态的工单列表")
async def handoffs_endpoint(service: AdminServiceDep, _: StaffRoleDep):
    return await service.get_handoffs()


@router.get("/handoffs/{handoff_id}/messages", description="查询指定工单对应的会话下所有消息")
async def get_messages_endpoint(handoff_id: str, service: AdminServiceDep, _: StaffRoleDep):
    return await service.get_messages(handoff_id)


@router.post("/handoffs/{handoff_id}/accept", description="客服接收指定工单", status_code=status.HTTP_204_NO_CONTENT)
async def accept_handoff_endpoint(handoff_id: str, service: AdminServiceDep, staff_role: StaffRoleDep):
    await service.accept_handoff(handoff_id, staff_role.user_id)


@router.post("/handoffs/{handoff_id}/messages", description="客服回复")
async def reply_endpoint(handoff_id: str, payload: ReplyRequest, service: AdminServiceDep, _: StaffRoleDep):
    await service.reply_message(handoff_id, payload)


@router.post("/handoffs/{handoff_id}/resolve", description="客服关闭工单，结束服务")
async def resolve_endpoint(handoff_id: str, service: AdminServiceDep, _: StaffRoleDep):
    await service.resolve_handoff(handoff_id)


@router.get("/admin/metrics")
async def get_metric_endpoint(service: AdminServiceDep, _: AdminRoleDep) -> dict[str, Any]:
    return await service.get_metric()
