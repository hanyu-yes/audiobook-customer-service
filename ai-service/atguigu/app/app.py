import logging

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from atguigu.agent.agent import create_ai_agent
from atguigu.app.routers import admin, run

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def lifespan(app: FastAPI):
    app.state.agent = create_ai_agent()
    yield


app = FastAPI(title="Audiobook AI Service", lifespan=lifespan)

app.include_router(run.router)
app.include_router(admin.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
