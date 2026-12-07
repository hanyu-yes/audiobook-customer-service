import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from atguigu.app.models.models import Base
from atguigu.common.event_loop import run_async
from atguigu.common.settings import get_settings

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

engine = create_async_engine(url=get_settings().database_url, echo=False)
AsyncSessionFactory = async_sessionmaker(engine, expire_on_commit=False)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        yield session


async def init_db():
    logger.info("准备初始化 customer-service 的表结构")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    logger.info("初始化 customer-service 的表结构完成")


if __name__ == "__main__":
    run_async(init_db())
