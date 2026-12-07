from typing import Any

from fastapi import APIRouter, HTTPException, UploadFile, status

from atguigu.app.dependencies import AdminDep, AdminServiceDep
from atguigu.infrastructure.embedding import EmbeddingError

router = APIRouter(prefix="/api/v1", tags=["管理员端对应的路由"])


@router.post("/knowledge/upload")
async def upload_knowledge_endpoint(
    _: AdminDep,
    file: UploadFile,
    service: AdminServiceDep,
) -> dict[str, Any]:
    file_bytes = await file.read()
    try:
        chunks = await service.upload_knowledge(file.filename, file_bytes)
    except EmbeddingError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return {"file_name": file.filename, "chunks": chunks}


@router.get("/knowledge")
async def list_knowledge_endpoint(
    _: AdminDep,
    service: AdminServiceDep,
) -> list[dict[str, Any]]:
    return await service.list_knowledge()


@router.get("/admin/metrics")
async def get_metric_endpoint(
    _: AdminDep,
    service: AdminServiceDep,
) -> dict[str, Any]:
    return await service.get_metric()


@router.get("/runs")
async def get_metric_runs_endpoint(
    _: AdminDep,
    service: AdminServiceDep,
) -> list[dict[str, Any]]:
    return await service.get_metric_runs()


@router.get("/runs/{trace_id}")
async def get_traces_detail_endpoint(
    trace_id: str,
    _: AdminDep,
    service: AdminServiceDep,
) -> dict[str, Any]:
    return await service.get_trace_detail(trace_id)
