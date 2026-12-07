from typing import Any

from fastapi import HTTPException

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.enums import HandoffStatus, ConversationMode, MessageRole
from atguigu.app.models.models import Conversation, Handoff, Message
from atguigu.app.schemas import ReplyRequest
from atguigu.app.services.realtime import RealTimeService
from atguigu.common.utils import get_uid, get_utcnow


class AdminService:
    def __init__(self, session: AsyncSession):
        self._session = session
        self._realtime_service = RealTimeService(session)

    def create_handoffs(self, conversation: Conversation, *, summary: str):
        handoffs = Handoff(
            conversation_id=conversation.id,
            user_id=conversation.user_id,
            summary=summary,
            status=HandoffStatus.WAITING,
        )
        self._session.add(handoffs)

    async def get_handoffs(self) -> list[Handoff]:
        stmt = select(Handoff).where(
            Handoff.status.in_([HandoffStatus.WAITING, HandoffStatus.ACTIVE])
        ).order_by(Handoff.created_at)
        return list((await self._session.scalars(stmt)).all())

    async def get_messages(self, handoff_id: str) -> dict[str, Any]:
        stmt = select(Message).join(Handoff, Handoff.conversation_id == Message.conversation_id).where(
            Handoff.id == handoff_id
        ).order_by(Message.created_at)
        messages = (await self._session.scalars(stmt)).all()
        return {"messages": messages}

    async def accept_handoff(self, handoff_id: str, staff_id: str):
        handoff, conversation = await self._get_handoff_conversation(handoff_id)
        if handoff.status == HandoffStatus.ACTIVE:
            raise HTTPException(status_code=409, detail="该工单已经被接入，请勿重试抢单")
        handoff.status = HandoffStatus.ACTIVE
        handoff.staff_id = staff_id
        conversation.mode = ConversationMode.HUMAN
        self.save_human_reply(conversation, reply_text=f"客服{staff_id}已经接入工单，请问您有什么需要帮助的？")
        await self._session.commit()

    async def _get_handoff_conversation(self, handoff_id: str) -> tuple[Handoff, Conversation]:
        handoff = await self._session.scalar(
            select(Handoff).where(Handoff.id == handoff_id).with_for_update()
        )
        conversation = await self._session.scalar(
            select(Conversation).where(Conversation.id == handoff.conversation_id).with_for_update()
        )
        return handoff, conversation

    async def reply_message(self, handoff_id: str, payload: ReplyRequest):
        _, conversation = await self._get_handoff_conversation(handoff_id)
        self.save_human_reply(conversation, reply_text=payload.text)
        await self._session.commit()

    def save_human_reply(self, conversation: Conversation, *, reply_text: str):
        message = Message(
            message_id=get_uid("human"),
            conversation_id=conversation.id,
            role=MessageRole.HUMAN,
            message_type="text",
            content={"text": reply_text},
        )
        self._session.add(message)
        conversation.last_active_at = get_utcnow()
        self._realtime_service.add_events(message, conversation, notify_user=True)

    async def resolve_handoff(self, handoff_id: str):
        handoff, conversation = await self._get_handoff_conversation(handoff_id)
        handoff.status = HandoffStatus.RESOLVED
        conversation.mode = ConversationMode.AI
        self.save_human_reply(conversation, reply_text="人工客服已经结束本次服务，稍后由 AI 继续为您服务")
        await self._session.commit()

    async def get_metric(self) -> dict[str, Any]:
        return {
            "conversations": await self._get_count(Conversation.id),
            "handoffs": await self._get_count(Handoff.id),
            "queued": await self._get_count(Conversation.id, Conversation.mode == ConversationMode.QUEUED),
            "human": await self._get_count(Conversation.id, Conversation.mode == ConversationMode.HUMAN),
        }

    async def _get_count(self, col, *condition_expr) -> int:
        return await self._session.scalar(select(func.count(col)).where(*condition_expr))
