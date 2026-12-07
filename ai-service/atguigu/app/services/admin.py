from io import BytesIO
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.models import KnowledgeChunk, AgentTrace, AgentToolCall
from atguigu.app.services.knowledge import index_knowledge_document


class AdminService:

    def __init__(self, session: AsyncSession):
        self._session = session

    async def upload_knowledge(self, file_name: str, file_bytes: bytes) -> int:
        content = self._extract_content(file_name, file_bytes)
        return await index_knowledge_document(self._session, file_name, content)

    @staticmethod
    def _extract_content(file_name: str, file_bytes: bytes) -> str:
        suffix = Path(file_name).suffix.lower()
        if suffix == ".pdf":
            pdf_reader = PdfReader(BytesIO(file_bytes))
            return "\n".join(page.extract_text() or "" for page in pdf_reader.pages)
        # 支持 .md / .txt 等纯文本格式，便于维护听书平台规则知识库
        return file_bytes.decode("utf-8")

    async def list_knowledge(self) -> list[dict[str, Any]]:
        stmt = select(KnowledgeChunk).order_by(KnowledgeChunk.file_name, KnowledgeChunk.created_at)
        chunks = list((await self._session.scalars(stmt)).all())
        documents: dict[str, list[KnowledgeChunk]] = {}
        for chunk in chunks:
            documents.setdefault(chunk.file_name, []).append(chunk)
        return [
            {
                "id": parts[0].id,
                "file_name": file_name,
                "content": "\n".join(part.content for part in parts),
                "chunk_count": len(parts),
                "created_at": parts[0].created_at,
            }
            for file_name, parts in documents.items()
        ]

    async def get_metric(self) -> dict[str, Any]:
        return {
            "agent_runs": await self._scalar(func.count(AgentTrace.id)),
            "average_latency_ms": await self._scalar(func.avg(AgentTrace.latency_ms)),
            "input_tokens": await self._scalar(func.sum(AgentTrace.input_tokens)),
            "output_tokens": await self._scalar(func.sum(AgentTrace.output_tokens)),
        }

    async def _scalar(self, expr):
        return await self._session.scalar(select(expr))

    async def get_metric_runs(self) -> list[dict[str, Any]]:
        stmt = select(AgentTrace).order_by(AgentTrace.created_at.desc()).limit(30)
        traces = list((await self._session.scalars(stmt)).all())
        return [
            {
                "id": trace.id,
                "conversation_id": trace.conversation_id,
                "state": ((trace.result or {}).get("reply_type")) or trace.status,
                "model_name": trace.model_name,
                "latency_ms": trace.latency_ms,
                "input_tokens": trace.input_tokens,
                "output_tokens": trace.output_tokens,
            }
            for trace in traces
        ]

    async def get_trace_detail(self, trace_id: str) -> dict[str, Any]:
        trace = await self._session.get(AgentTrace, trace_id)
        tool_calls = list(
            (await self._session.scalars(
                select(AgentToolCall).where(AgentToolCall.trace_id == trace_id)
            )).all()
        )
        return {
            "run": {
                "id": trace.id,
                "state": ((trace.result or {}).get("reply_type")) or trace.status,
                "prompt_version": trace.prompt_version,
                "outcome": trace.result,
                "input_tokens": trace.input_tokens,
                "output_tokens": trace.output_tokens,
            },
            "tool_calls": [
                {
                    "tool_call_id": tool_call.tool_call_id,
                    "tool_name": tool_call.tool_name,
                    "arguments": tool_call.arguments,
                    "latency_ms": tool_call.latency_ms,
                }
                for tool_call in tool_calls
            ],
        }
