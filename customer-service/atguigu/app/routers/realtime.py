import asyncio
import logging
from asyncio import FIRST_COMPLETED
from typing import Any

from fastapi import APIRouter, WebSocket, status

from atguigu.app.services.auth import decode_access_token
from atguigu.infrastructure.redis_client import redis_client

router = APIRouter(prefix="/api/v1", tags=["实时事件订阅者路由"])


@router.websocket("/realtime")
async def realtime(ws: WebSocket):
    await ws.accept()
    access_token = ""
    try:
        user_info: dict[str, Any] = await ws.receive_json()
        access_token = user_info["token"]
    except Exception as exc:
        logging.exception("用户认证信息获取失败原因%s", str(exc))
        await ws.close(code=status.WS_1008_POLICY_VIOLATION, reason="用户未认证")
        return
    current_user = decode_access_token(access_token)
    target_channel = current_user.user_id if current_user.role == "user" else "staff"
    await ws.send_json({"event_type": "connected"})

    async with redis_client.pubsub() as pubsub:
        await pubsub.subscribe(target_channel)

        async def event_forward():
            async for message in pubsub.listen():
                if message["type"] == "message":
                    channel_data = message["data"]
                    await ws.send_text(channel_data)

        async def listen_ws():
            while True:
                await ws.receive_text()

        tasks = [
            asyncio.create_task(event_forward()),
            asyncio.create_task(listen_ws()),
        ]
        done, pending = await asyncio.wait(tasks, return_when=FIRST_COMPLETED)
        for p in pending:
            p.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
