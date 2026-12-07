from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.common.utils import get_utcnow
from atguigu.app.models.models import Message, Conversation, RealtimeEvent


class RealTimeService:
    def __init__(self, session: AsyncSession):
        self.session = session

    def add_events(
        self,
        message: Message,
        conversation: Conversation,
        *,
        notify_user: bool = False,
        notify_staff: bool = False,
    ):
        target_channels = []
        if notify_user:
            target_channels.append(conversation.user_id)
        if notify_staff:
            target_channels.append("staff")

        channel_data = {
            "conversation_mode": conversation.mode,
            "role": message.role,
            "content": message.content,
        }

        for target_channel in target_channels:
            self.session.add(RealtimeEvent(
                target=target_channel,
                data=channel_data,
            ))

    async def get_unpublish_event(self) -> RealtimeEvent | None:
        stmt = select(RealtimeEvent).where(RealtimeEvent.published_at.is_(None)).order_by(RealtimeEvent.id)
        return await self.session.scalar(stmt)

    async def mark_published(self, event: RealtimeEvent):
        event.published_at = get_utcnow()
        await self.session.commit()
