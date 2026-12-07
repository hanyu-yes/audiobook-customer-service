import asyncio
import json
import logging

from redis import RedisError

from atguigu.app.services.realtime import RealTimeService
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import AsyncSessionFactory
from atguigu.infrastructure.redis_client import redis_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RealtimeWorker:
    def __init__(self):
        self._setting = get_settings()
        self._session_factory = AsyncSessionFactory
        self._redis_client = redis_client

    async def start(self):
        logger.info("Realtime Worker 已启动")

        while True:
            claimed_event = await self._claim_process_event()
            if not claimed_event:
                await asyncio.sleep(1)

    async def _claim_process_event(self) -> bool:
        async with self._session_factory() as session:
            realtime_service = RealTimeService(session)
            event = await realtime_service.get_unpublish_event()
            if event is None:
                return False
            channel = event.target
            channel_data = event.data
            try:
                await self._redis_client.publish(channel, json.dumps(channel_data))
            except RedisError as exc:
                logger.exception("发布事件到Redis通道%s失败，原因:%s", channel, str(exc))
                return False
            await realtime_service.mark_published(event)
            return True
