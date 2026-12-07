import asyncio
import json
import logging
from typing import Any

import httpx
from redis import RedisError

from atguigu.app.models.enums import TurnStatus
from atguigu.app.services.auth import encode_access_token, resolve_audio_user_id
from atguigu.app.services.chat import ChatService
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import AsyncSessionFactory
from atguigu.infrastructure.redis_client import redis_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AIWorker:
    def __init__(self):
        self._settings = get_settings()
        self._session_factory = AsyncSessionFactory

    async def start(self):
        logger.info("AI Worker 已启动")

        while True:
            claimed_turn = await self._claim_process_turn()
            if not claimed_turn:
                await asyncio.sleep(self._settings.ai_worker_poll_interval_ms / 1000)

    async def _claim_process_turn(self) -> bool:
        async with self._session_factory() as session:
            chat_service = ChatService(session)
            claimed_turn_payload = await chat_service.claim_turn_build_payload()
            if claimed_turn_payload is None:
                return False
            claimed_turn, payload, user_id = claimed_turn_payload
            audio_user_id = await resolve_audio_user_id(session, user_id)
            ai_result, error = await self._call_ai_service(
                payload, audio_user_id, user_id, claimed_turn.id
            )
            await chat_service.finish_turn(claimed_turn, ai_result, error)
            if claimed_turn.status != TurnStatus.COMPLETED:
                await self._publish_stream_cancel(user_id, claimed_turn.id)
            return True

    async def _call_ai_service(
        self,
        payload: dict[str, Any],
        audio_user_id: str,
        user_id: str,
        stream_id: str,
    ) -> tuple[dict[str, Any] | None, Exception | None]:
        access_token = encode_access_token(audio_user_id)
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-Internal-Service-Token": self._settings.internal_service_token,
        }
        timeout = httpx.Timeout(self._settings.ai_timeout_seconds, connect=3)
        final_result: dict[str, Any] | None = None
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
                async with client.stream(
                    "POST",
                    f"{self._settings.ai_service_url}/internal/v1/agent/runs/stream",
                    headers=headers,
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    async with asyncio.timeout(self._settings.ai_timeout_seconds):
                        async for event_type, event_data in self._iter_sse_events(response):
                            if event_type == "delta":
                                text = event_data.get("text")
                                if text:
                                    await self._publish_stream_event(user_id, {
                                        "event_type": "message.stream",
                                        "stream_id": stream_id,
                                        "role": "AI",
                                        "content": {"text": text},
                                    })
                            elif event_type == "reset":
                                await self._publish_stream_cancel(user_id, stream_id)
                            elif event_type == "final":
                                final_result = event_data.get("result")
                            elif event_type == "error":
                                raise RuntimeError(event_data.get("message", "AI Service 流式调用失败"))
            if final_result is None:
                raise RuntimeError("AI Service 流式调用未返回最终结果")
            return final_result, None
        except Exception as exc:
            logger.exception("会话 %s 调用 AI Service 失败: %s", payload["conversation_id"], exc)
            return None, exc

    @staticmethod
    async def _iter_sse_events(response: httpx.Response):
        event_type = "message"
        async for raw_line in response.aiter_lines():
            if not raw_line:
                event_type = "message"
                continue
            if raw_line.startswith("event:"):
                event_type = raw_line[6:].strip()
            elif raw_line.startswith("data:"):
                raw_data = raw_line[5:].strip()
                yield event_type, json.loads(raw_data or "{}")

    async def _publish_stream_event(self, user_id: str, event: dict[str, Any]) -> None:
        try:
            await redis_client.publish(user_id, json.dumps(event, ensure_ascii=False))
        except RedisError as exc:
            logger.warning("推送流式事件到通道 %s 失败: %s", user_id, exc)

    async def _publish_stream_cancel(self, user_id: str, stream_id: str) -> None:
        await self._publish_stream_event(user_id, {
            "event_type": "message.stream.cancel",
            "stream_id": stream_id,
        })
