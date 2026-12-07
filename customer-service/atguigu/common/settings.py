from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE_PATH = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    database_url: str = Field(
        "mysql+aiomysql://root:123456@127.0.0.1:3306/audiobook_customer_service?charset=utf8mb4",
        description="MySQL 数据库连接地址",
    )
    jwt_secret: str = Field("audiobook-secret", description="JWT 加密、解密时对应的密钥")
    jwt_algorithm: str = Field("HS256", description="JWT 加密、解密时对应的算法")
    api_host: str = Field("0.0.0.0", description="customer-service 服务监听地址")
    api_port: int = Field(8010, description="customer-service 服务端口")
    cors_origins: list[str] = Field(
        [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ],
        description="跨域允许的源",
    )

    conversation_idle_timeout_minutes: int = Field(30, description="AI 模式下会话的有效时间")
    message_merge_delay_ms: int = Field(800, description="AI 模式下消息的防抖时间窗口阈值")
    internal_service_token: str = Field("audiobook-internal-token", description="服务内部访问令牌")
    ai_worker_poll_interval_ms: int = Field(100, description="Worker 领取 Turn 的时间间隔")
    ai_timeout_seconds: int = Field(30, description="请求 AI Service 的 http 超时时间")
    ai_service_url: str = Field("http://127.0.0.1:8011", description="AI Service 服务地址")
    ai_worker_max_attempts: int = Field(3, description="当前轮次重试 AI Service 调用次数")
    ai_worker_retry_delay_seconds: int = Field(2, description="重试延时")
    register_audio_user_base: int = Field(100, description="注册账号绑定听友档案的起始用户 ID")
    register_audio_user_span: int = Field(400, description="注册账号可绑定的听友档案数量")

    model_config = SettingsConfigDict(env_file=ENV_FILE_PATH, extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
