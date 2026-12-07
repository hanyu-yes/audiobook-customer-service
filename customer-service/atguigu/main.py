import uvicorn

from atguigu.app.app import app
from atguigu.common.event_loop import run_async
from atguigu.common.settings import get_settings


async def start_uvicorn():
    settings = get_settings()
    config = uvicorn.Config(
        app=app,
        host=settings.api_host,
        port=settings.api_port,
        loop="none",
    )
    server = uvicorn.Server(config)
    await server.serve()


if __name__ == "__main__":
    run_async(start_uvicorn())
