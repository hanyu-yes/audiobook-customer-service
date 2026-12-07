import asyncio

from atguigu.app.models.models import Base
from atguigu.app.services.knowledge import rebuild_knowledge_index
from atguigu.infrastructure.db import async_engine, async_session_factory


async def main() -> None:
    async with async_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with async_session_factory() as session:
        stats = await rebuild_knowledge_index(session)
    print(f"知识库索引重建完成：{stats}")
    await async_engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
