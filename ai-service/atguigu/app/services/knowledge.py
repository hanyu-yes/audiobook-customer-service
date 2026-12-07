import math
import re
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.models import KnowledgeChunk, KnowledgeEmbedding
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import async_session_factory
from atguigu.infrastructure.embedding import embedding_client

CHUNK_SIZE = 500
CHUNK_OVERLAP = 80
_SENTENCE_BOUNDARY = re.compile(r"(?<=[。！？!?；;])")


def split_content(content: str) -> list[str]:
    text = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return []

    pieces: list[str] = []
    for paragraph in (raw.strip() for raw in text.split("\n")):
        if not paragraph:
            continue
        if len(paragraph) <= CHUNK_SIZE:
            pieces.append(paragraph)
            continue
        pieces.extend(sentence for sentence in _SENTENCE_BOUNDARY.split(paragraph) if sentence)

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if len(piece) > CHUNK_SIZE:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(piece[start:start + CHUNK_SIZE] for start in range(0, len(piece), CHUNK_SIZE))
            continue
        if not current:
            current = piece
            continue
        if len(current) + 1 + len(piece) <= CHUNK_SIZE:
            current = f"{current}\n{piece}"
            continue
        chunks.append(current)
        current = _prepend_overlap(chunks[-1], piece)

    if current:
        chunks.append(current)
    return _dedupe(chunks)


def _prepend_overlap(previous: str, piece: str) -> str:
    prefix = previous[-CHUNK_OVERLAP:] if len(previous) > CHUNK_OVERLAP else previous
    return f"{prefix}\n{piece}" if prefix else piece


def _dedupe(chunks: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for chunk in chunks:
        if chunk and chunk not in seen:
            seen.add(chunk)
            result.append(chunk)
    return result


async def index_knowledge_document(session: AsyncSession, file_name: str, content: str) -> int:
    chunks = split_content(content)
    if not chunks:
        raise ValueError("文档内容为空，无法建立知识库索引")

    old_ids = list((await session.scalars(
        select(KnowledgeChunk.id).where(KnowledgeChunk.file_name == file_name)
    )).all())
    if old_ids:
        await session.execute(delete(KnowledgeEmbedding).where(KnowledgeEmbedding.chunk_id.in_(old_ids)))
        await session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.id.in_(old_ids)))

    records = [KnowledgeChunk(file_name=file_name, content=chunk) for chunk in chunks]
    session.add_all(records)
    await session.flush()

    try:
        vectors = await embedding_client.embed_texts(chunks)
    except Exception:
        await session.rollback()
        raise

    model_name = get_settings().embedding_model
    session.add_all([
        KnowledgeEmbedding(chunk_id=record.id, model_name=model_name, embedding=vector)
        for record, vector in zip(records, vectors)
    ])
    await session.commit()
    return len(chunks)


async def rebuild_knowledge_index(session: AsyncSession) -> dict[str, int]:
    rows = list((await session.scalars(
        select(KnowledgeChunk).order_by(KnowledgeChunk.file_name, KnowledgeChunk.created_at)
    )).all())

    documents: dict[str, list[str]] = {}
    for row in rows:
        documents.setdefault(row.file_name, []).append(row.content)

    rebuilt_chunks = 0
    for file_name, parts in documents.items():
        rebuilt_chunks += await index_knowledge_document(session, file_name, "\n".join(parts))
    return {"documents": len(documents), "chunks": rebuilt_chunks}


async def search_kb(query: str) -> dict[str, Any]:
    settings = get_settings()
    async with async_session_factory() as session:
        chunk_count = await session.scalar(select(func.count(KnowledgeChunk.id)))
        if not chunk_count:
            return {
                "success": False,
                "code": "KNOWLEDGE_EMPTY",
                "message": "知识库暂未上传任何内容",
                "data": None,
            }

        rows = list((await session.execute(
            select(KnowledgeChunk, KnowledgeEmbedding)
            .join(KnowledgeEmbedding, KnowledgeEmbedding.chunk_id == KnowledgeChunk.id)
            .where(KnowledgeEmbedding.model_name == settings.embedding_model)
        )).all())
        if not rows:
            return {
                "success": False,
                "code": "KNOWLEDGE_NOT_INDEXED",
                "message": "知识库尚未建立向量索引，请先重建索引",
                "data": None,
            }

        query_vector = (await embedding_client.embed_texts([query]))[0]
        scored = sorted(
            ((cosine_similarity(query_vector, embedding.embedding), chunk) for chunk, embedding in rows),
            key=lambda item: item[0],
            reverse=True,
        )
        matches = [
            {"file_name": chunk.file_name, "content": chunk.content, "score": round(score, 4)}
            for score, chunk in scored[:settings.rag_top_k]
            if score >= settings.rag_min_score
        ]
        if not matches:
            return {
                "success": False,
                "code": "KNOWLEDGE_MISS",
                "message": "知识库中没有检索到与该问题相关的规则内容",
                "data": None,
            }

        return {
            "success": True,
            "code": "OK",
            "message": "知识检索成功",
            "data": {
                "query": query,
                "matches": matches,
                "content": "\n\n".join(
                    f"【{match['file_name']}】\n{match['content']}" for match in matches
                ),
            },
        }


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or len(left) != len(right):
        return 0.0
    dot_product = sum(a * b for a, b in zip(left, right))
    norm = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return dot_product / norm if norm else 0.0
