"""LLM Factory - LLM 客户端工厂函数"""
import logging
import os
from typing import Any, Dict, Optional

from .llm.base import LLMClient
from .llm.openai_client import OpenAIClient
from .llm.claude_client import ClaudeClient

logger = logging.getLogger(__name__)


def create_llm_client(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    api_base_url: Optional[str] = None,
    **kwargs
) -> LLMClient:
    """
    根据配置创建 LLM 客户端

    Args:
        provider: LLM 提供者，可选 "openai"、"anthropic"，None 则自动检测
        model_name: 模型名称，None 则使用默认模型
        api_key: API 密钥，None 则从环境变量读取
        api_base_url: API 基础 URL，用于兼容 OpenAI 兼容接口
        **kwargs: 其他参数

    Returns:
        LLMClient 实例

    Raises:
        ValueError: 当无法创建客户端时
    """
    # 从环境变量读取 API key
    if api_key is None:
        if provider == "openai" or (provider is None and "OPENAI_API_KEY" in os.environ):
            api_key = os.environ.get("OPENAI_API_KEY")
        elif provider == "anthropic" or (provider is None and "ANTHROPIC_API_KEY" in os.environ):
            api_key = os.environ.get("ANTHROPIC_API_KEY")
        elif "ANTHROPIC_API_KEY" in os.environ:
            api_key = os.environ.get("ANTHROPIC_API_KEY")
            provider = provider or "anthropic"
        elif "OPENAI_API_KEY" in os.environ:
            api_key = os.environ.get("OPENAI_API_KEY")
            provider = provider or "openai"

    # 自动检测 provider
    if provider is None:
        if api_key and api_key.startswith("sk-ant"):
            provider = "anthropic"
        elif api_key and api_key.startswith("sk-"):
            provider = "openai"
        else:
            # 尝试使用 anthropic（更常见的配置）
            provider = "anthropic"

    # 创建客户端
    if provider == "openai":
        return OpenAIClient(
            model_name=model_name,
            api_key=api_key,
            api_base_url=api_base_url,
            **kwargs
        )
    elif provider == "anthropic":
        return ClaudeClient(
            model_name=model_name,
            api_key=api_key,
            api_base_url=api_base_url,
            **kwargs
        )
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")


def detect_available_provider() -> Optional[str]:
    """检测可用的 LLM 提供者"""
    # 优先检测 Anthropic
    try:
        client = ClaudeClient()
        if client.health_check():
            return "anthropic"
    except Exception:
        pass

    # 检测 OpenAI
    try:
        client = OpenAIClient()
        if client.health_check():
            return "openai"
    except Exception:
        pass

    return None
