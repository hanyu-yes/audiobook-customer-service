"""把 docs/knowledge 下的规则文档通过管理员接口上传到知识库。"""
import asyncio
from pathlib import Path

import httpx
import jwt

from atguigu.common.settings import get_settings

DOCS_DIR = Path(__file__).resolve().parents[2] / "docs" / "knowledge"
AI_BASE_URL = "http://127.0.0.1:8011"


async def main() -> None:
    settings = get_settings()
    token = jwt.encode(
        {"user_id": "admin_001", "role": "admin", "nickname": "管理员"},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
        for path in sorted(DOCS_DIR.glob("*.md")):
            files = {"file": (path.name, path.read_bytes(), "text/markdown")}
            response = await client.post(
                f"{AI_BASE_URL}/api/v1/knowledge/upload",
                headers={"Authorization": f"Bearer {token}"},
                files=files,
            )
            print(path.name, response.status_code, response.text)


if __name__ == "__main__":
    asyncio.run(main())
