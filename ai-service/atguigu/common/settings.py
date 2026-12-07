from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    database_url: str = Field(
        "mysql+aiomysql://root:123456@127.0.0.1:3306/audiobook_ai_service?charset=utf8mb4",
        description="AI 服务 MySQL 数据库连接地址",
    )
    api_host: str = Field("0.0.0.0", description="服务监听地址")
    api_port: int = Field(8011, description="服务监听端口")
    internal_service_token: str = Field("audiobook-internal-token", description="微服务内部调用共享令牌")
    jwt_secret: str = Field("audiobook-secret", description="JWT 签名密钥")
    jwt_algorithm: str = Field("HS256", description="JWT 签名算法")

    audio_data_base_url: str = Field(
        "http://127.0.0.1:8005/api/v1", description="听书平台业务服务接口地址"
    )
    audio_data_timeout_seconds: float = Field(8.0, description="调用听书平台业务服务的 HTTP 超时秒数")
    audio_data_channel_id: int = Field(1, description="搜索接口使用的渠道 ID（官网 Web）")

    llm_provider: Literal["deepseek", "qwen"] = Field("deepseek", description="大模型提供商类型")
    llm_model: str = Field("deepseek-chat", description="主模型（DeepSeek）名称")
    llm_api_key: str = Field("", description="主模型 API Key")
    llm_base_url: str = Field("https://api.deepseek.com", description="主模型接口基础地址")
    llm_timeout_seconds: float = Field(15.0, description="单次调用大模型的超时秒数")
    llm_max_retries: int = Field(0, description="主模型失败时 SDK 内部重试次数（0 表示直接回退备用模型）")

    llm_fallback_model: str = Field("qwen3.8-max-0902", description="备用大模型名称")
    llm_fallback_max_retries: int = Field(1, description="备用模型调用失败时的 SDK 内部重试次数")
    llm_fallback_api_key: str = Field("", description="备用大模型 API Key")
    llm_fallback_base_url: str = Field(
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        description="备用大模型接口基础地址（OpenAI 兼容模式）",
    )
    embedding_base_url: str = Field("", description="向量模型接口基础地址（留空复用备用模型接口）")
    embedding_api_key: str = Field("", description="向量模型 API Key（留空复用备用模型 Key）")
    embedding_model: str = Field("text-embedding-v3", description="向量模型名称")
    embedding_dimensions: int = Field(1024, description="向量维度，需与知识库索引一致")
    embedding_batch_size: int = Field(10, description="单批向量化文本条数")
    embedding_timeout_seconds: float = Field(30.0, description="向量模型调用超时秒数")
    rag_top_k: int = Field(3, description="知识检索返回的最大片段数")
    rag_min_score: float = Field(0.3, description="知识检索余弦相似度下限")

    history_message_limit: int = Field(30, description="注入上下文的最大历史消息条数")
    history_character_budget: int = Field(12000, description="注入上下文的最大历史字符预算")
    prompt_version: str = Field("audiobook-support-v1", description="当前系统提示词版本号")
    agent_max_attempts: int = Field(2, description="Agent 输出校验失败后的最大尝试次数（含首次）")

    typesafe_api_key: str = Field("", description="TypeSafe Jev 模型 API Key")
    typesafe_base_url: str = Field("https://api.typesafe.ai", description="TypeSafe Jev 接口基础地址")
    typesafe_model: str = Field("jev-latest", description="TypeSafe System One 决策模型名称")

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
