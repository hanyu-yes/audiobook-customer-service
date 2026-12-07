from typing import Any

import httpx

from atguigu.common.settings import get_settings


class EmbeddingError(RuntimeError):
    pass


class EmbeddingClient:
    """OpenAI 兼容 /embeddings 客户端，默认复用备用模型的 DashScope 通道。"""

    def __init__(self) -> None:
        settings = get_settings()
        self._settings = settings
        self._base_url = (settings.embedding_base_url or settings.llm_fallback_base_url).rstrip("/")
        self._api_key = settings.embedding_api_key or settings.llm_fallback_api_key

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        batch_size = self._settings.embedding_batch_size
        async with httpx.AsyncClient(
            timeout=self._settings.embedding_timeout_seconds,
            trust_env=True,
        ) as client:
            for start in range(0, len(texts), batch_size):
                vectors.extend(await self._embed_batch(client, texts[start:start + batch_size]))
        return vectors

    async def _embed_batch(self, client: httpx.AsyncClient, batch: list[str]) -> list[list[float]]:
        try:
            response = await client.post(
                f"{self._base_url}/embeddings",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": self._settings.embedding_model, "input": batch},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"向量模型调用失败：{exc}") from exc

        try:
            items: list[dict[str, Any]] = sorted(response.json()["data"], key=lambda item: item["index"])
            vectors = [item["embedding"] for item in items]
        except (KeyError, TypeError, ValueError) as exc:
            raise EmbeddingError("向量模型返回了无法解析的结果") from exc

        if len(vectors) != len(batch):
            raise EmbeddingError(f"向量模型返回条数不匹配：期望 {len(batch)}，实际 {len(vectors)}")
        if vectors and len(vectors[0]) != self._settings.embedding_dimensions:
            raise EmbeddingError(
                f"向量维度与配置不一致：期望 {self._settings.embedding_dimensions}，实际 {len(vectors[0])}"
            )
        return vectors


embedding_client = EmbeddingClient()
