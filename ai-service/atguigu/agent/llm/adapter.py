from langchain_deepseek import ChatDeepSeek
from langchain_openai import ChatOpenAI
from typesafe_sdk import AsyncTypeSafeClient

from atguigu.common.settings import get_settings


def get_deepseek_model_client():
    return ChatDeepSeek(
        model=get_settings().llm_model,
        api_key=get_settings().llm_api_key,
        base_url=get_settings().llm_base_url,
        timeout=get_settings().llm_timeout_seconds,
        max_retries=get_settings().llm_max_retries,
        temperature=0,
        extra_body={
            "thinking": {
                "type": "disabled",
            }
        },
    )


def get_qwen_model_client():
    return ChatOpenAI(
        model=get_settings().llm_fallback_model,
        api_key=get_settings().llm_fallback_api_key,
        base_url=get_settings().llm_fallback_base_url,
        timeout=get_settings().llm_timeout_seconds,
        max_retries=get_settings().llm_fallback_max_retries,
        temperature=0,
        extra_body={"enable_thinking": False},
    )


def get_jev_client() -> AsyncTypeSafeClient:
    settings = get_settings()
    return AsyncTypeSafeClient(
        api_key=settings.typesafe_api_key,
        base_url=settings.typesafe_base_url,
        model=settings.typesafe_model,
    )
