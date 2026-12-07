from typing import Any

import httpx

from atguigu.common.settings import get_settings


class AudioDataClient:
    """听书平台业务服务客户端：用 X-User-Id 请求头按用户维度查询业务数据。"""

    def __init__(self, user_id: str):
        self.user_id = user_id
        self.setting = get_settings()

    async def get_json(
        self,
        resource_path: str,
        query_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        request_url = f"{self.setting.audio_data_base_url}{resource_path}"
        request_headers = {
            "X-User-Id": self.user_id,
        }

        async with httpx.AsyncClient(
            timeout=self.setting.audio_data_timeout_seconds,
            trust_env=False,
        ) as http_client:
            response = await http_client.get(
                request_url,
                headers=request_headers,
                params=query_params,
            )
            return self._to_tool_result(response)

    @staticmethod
    def _to_tool_result(response: httpx.Response) -> dict[str, Any]:
        """把业务服务的统一响应 {code,message,data} 转成工具层四字段结构。"""
        try:
            payload = response.json()
        except ValueError:
            response.raise_for_status()
            return {
                "success": False,
                "code": "INVALID_RESPONSE",
                "message": "业务服务返回了无法解析的响应内容",
                "data": None,
            }

        if isinstance(payload, dict) and payload.get("code") == 0:
            return {
                "success": True,
                "code": "OK",
                "message": payload.get("message", "ok"),
                "data": payload.get("data"),
            }

        # 业务侧的错误响应（如 ORDER_NOT_FOUND、USER_NOT_FOUND_OR_DISABLED）按可信事实返回给模型
        if isinstance(payload, dict) and "code" in payload:
            return {
                "success": False,
                "code": str(payload.get("code")),
                "message": payload.get("message", "业务服务返回异常"),
                "data": None,
            }

        response.raise_for_status()
        return {
            "success": False,
            "code": f"HTTP_{response.status_code}",
            "message": "业务服务调用失败",
            "data": None,
        }
