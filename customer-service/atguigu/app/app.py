import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from atguigu.app.routers import admin, auth, chat, realtime
from atguigu.app.worker.ai import AIWorker
from atguigu.app.worker.realtime import RealtimeWorker
from atguigu.common.settings import get_settings


async def lifespan(app: FastAPI):
    asyncio.create_task(AIWorker().start())
    asyncio.create_task(RealtimeWorker().start())
    yield


app = FastAPI(description="听书平台智能客服 - 会话与人工转接服务", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(realtime.router)
