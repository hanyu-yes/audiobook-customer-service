from datetime import timedelta
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.enums import MessageRole, ConversationMode, TurnStatus
from atguigu.app.models.models import Message, Conversation, ConversationTurn
from atguigu.app.schemas import ChatMessageRequest
from atguigu.app.services.realtime import RealTimeService
from atguigu.app.services.admin import AdminService
from atguigu.common.settings import get_settings
from atguigu.common.utils import get_utcnow, get_uid


class ChatService:

    def __init__(self, session: AsyncSession):
        self._session = session
        self._settings = get_settings()
        self._realtime_service = RealTimeService(session)
        self._admin_service = AdminService(session)

    async def get_chat_history(self, user_id: str) -> dict[str, Any]:
        stmt = (select(Message)
                .join(Conversation, Conversation.id == Message.conversation_id)
                .where(Conversation.user_id == user_id)
                .order_by(Message.id))

        records = (await self._session.scalars(stmt)).all()
        messages = [
            {
                "conversation_id": record.conversation_id,
                "role": record.role,
                "content": record.content,
            }
            for record in records
        ]
        active_conversation = await self._get_or_create_conversation(user_id)

        await self._session.commit()
        return {
            "conversation_id": active_conversation.id,
            "conversation_mode": active_conversation.mode,
            "messages": messages,
        }

    async def process_chat_message(self, payload: ChatMessageRequest, user_id: str):
        stmt = select(Message).where(Message.message_id == payload.message_id)
        message = await self._session.scalar(stmt)

        if message:
            return

        conversation = await self._get_or_create_conversation(user_id)

        message = Message(
            message_id=payload.message_id,
            conversation_id=conversation.id,
            role=MessageRole.USER,
            message_type=payload.type,
            content=payload.content,
        )
        self._session.add(message)
        conversation.last_active_at = get_utcnow()

        if conversation.mode == ConversationMode.AI:
            await self._create_turn(conversation.id)
        else:
            self._realtime_service.add_events(message, conversation, notify_staff=True)
        await self._session.commit()

    async def _get_or_create_conversation(self, user_id: str) -> Conversation:
        stmt = select(Conversation).where(
            Conversation.user_id == user_id,
            Conversation.mode != ConversationMode.CLOSED,
        ).with_for_update()

        conversation = await self._session.scalar(stmt)

        if conversation:
            timeout = timedelta(minutes=self._settings.conversation_idle_timeout_minutes)
            if conversation.mode == ConversationMode.AI and get_utcnow() - conversation.last_active_at >= timeout:
                conversation.mode = ConversationMode.CLOSED
            else:
                return conversation

        conversation = Conversation(id=get_uid("conv"), user_id=user_id, mode=ConversationMode.AI)
        self._session.add(conversation)
        return conversation

    async def _create_turn(self, conversation_id: str) -> ConversationTurn:
        stmt = select(ConversationTurn).where(
            ConversationTurn.conversation_id == conversation_id,
            ConversationTurn.status == TurnStatus.COLLECTING,
        )
        turn = await self._session.scalar(stmt)

        if turn is None:
            turn = ConversationTurn(
                conversation_id=conversation_id,
                status=TurnStatus.COLLECTING,
                collect_until=get_utcnow() + timedelta(milliseconds=self._settings.message_merge_delay_ms),
            )
            self._session.add(turn)
        return turn

    async def claim_turn_build_payload(self) -> tuple[ConversationTurn, dict[str, Any], str] | None:
        stmt = select(ConversationTurn).where(
            ConversationTurn.status == TurnStatus.COLLECTING,
            ConversationTurn.collect_until <= get_utcnow(),
        ).order_by(ConversationTurn.created_at)

        claimed_turn = await self._session.scalar(stmt)
        if claimed_turn is None:
            return None
        conversation = await self._session.scalar(
            select(Conversation).where(Conversation.id == claimed_turn.conversation_id).with_for_update()
        )
        claimed_turn.status = TurnStatus.RUNNING
        claimed_turn.attempts += 1
        claimed_turn.snapshot_message_id = await self._get_latest_user_message_id(str(conversation.id))
        payload: dict[str, Any] = await self.build_request_payload(claimed_turn)
        await self._session.commit()
        return claimed_turn, payload, str(conversation.user_id)

    async def _get_latest_user_message_id(self, conversation_id: str) -> int | None:
        stmt = select(func.max(Message.id)).where(
            Message.conversation_id == conversation_id,
            Message.role == MessageRole.USER,
        )
        return await self._session.scalar(stmt)

    async def build_request_payload(self, claimed_turn: ConversationTurn) -> dict[str, Any]:
        stmt = select(func.max(Message.id)).where(
            Message.conversation_id == claimed_turn.conversation_id,
            Message.role != MessageRole.USER,
        )
        latest_no_user_message_id = await self._session.scalar(stmt) or 0
        latest_user_message_id = claimed_turn.snapshot_message_id
        turn_stmt = select(Message).where(
            Message.conversation_id == claimed_turn.conversation_id,
            Message.id > latest_no_user_message_id,
            Message.id <= latest_user_message_id,
        ).order_by(Message.id)
        turn_messages = (await self._session.scalars(turn_stmt)).all()
        history_stmt = select(Message).where(
            Message.conversation_id == claimed_turn.conversation_id,
            Message.id < turn_messages[0].id,
        ).order_by(Message.id.desc()).limit(30)
        history_messages = reversed((await self._session.scalars(history_stmt)).all())
        return {
            "conversation_id": claimed_turn.conversation_id,
            "message": [
                {"content": turn_message.content, "type": turn_message.message_type}
                for turn_message in turn_messages
            ],
            "history": [
                {
                    "content": history_message.content,
                    "type": history_message.message_type,
                    "role": history_message.role,
                }
                for history_message in history_messages
            ],
        }

    async def finish_turn(
        self,
        claimed_turn: ConversationTurn,
        ai_result: dict[str, Any] | None,
        error: Exception | None,
    ):
        conversation = await self._session.scalar(
            select(Conversation).where(Conversation.id == claimed_turn.conversation_id).with_for_update()
        )
        if claimed_turn.snapshot_message_id != await self._get_latest_user_message_id(str(conversation.id)):
            claimed_turn.status = TurnStatus.SUPERSEDED
            await self._session.commit()
            return
        if error is not None:
            if claimed_turn.attempts >= self._settings.ai_worker_max_attempts:
                claimed_turn.status = TurnStatus.FAILED
                self._admin_service.create_handoffs(
                    conversation,
                    summary="AI 服务多次调用分析，系统自动降级转接人工客服",
                )
                conversation.mode = ConversationMode.QUEUED
                self.save_ai_reply(conversation, {"text": "当前智能助手正忙，已自动为您转接人工客服处理，请稍候。"})
            else:
                claimed_turn.status = TurnStatus.COLLECTING
                claimed_turn.collect_until = get_utcnow() + timedelta(
                    seconds=self._settings.ai_worker_retry_delay_seconds
                )
            await self._session.commit()
            return

        claimed_turn.status = TurnStatus.COMPLETED
        if ai_result['reply_type'] == "REQUEST_HANDOFF":
            self._admin_service.create_handoffs(conversation, summary=ai_result['summary'])
            conversation.mode = ConversationMode.QUEUED

        self.save_ai_reply(conversation, ai_result)
        await self._session.commit()

    def save_ai_reply(self, conversation: Conversation, ai_result: dict[str, Any]):
        message = Message(
            message_id=get_uid("msg"),
            conversation_id=conversation.id,
            role=MessageRole.AI,
            message_type="text",
            content=ai_result,
        )
        self._session.add(message)
        conversation.last_active_at = get_utcnow()
        self._realtime_service.add_events(
            message,
            conversation,
            notify_user=True,
            notify_staff=conversation.mode == ConversationMode.QUEUED,
        )
