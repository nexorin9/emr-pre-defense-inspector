"""Configuration - 配置管理"""
import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class AppConfig:
    """应用配置"""
    # LLM 配置
    llm_provider: Optional[str] = None
    model_name: Optional[str] = None
    api_key: Optional[str] = None
    api_base_url: Optional[str] = None

    # 缓存配置
    cache_enabled: bool = True
    cache_ttl: int = 86400  # 24小时
    cache_dir: str = os.path.expanduser("~/.cache/emr-pre-defense")

    # 引擎配置
    default_engine: str = "auto"  # auto, llm, rule

    # 输出配置
    default_output_format: str = "terminal"  # json, markdown, terminal, html

    @classmethod
    def from_env(cls) -> "AppConfig":
        """从环境变量加载配置"""
        return cls(
            llm_provider=os.environ.get("LLM_PROVIDER"),
            model_name=os.environ.get("MODEL_NAME"),
            api_key=os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            api_base_url=os.environ.get("API_BASE_URL"),
            cache_enabled=os.environ.get("CACHE_ENABLED", "true").lower() == "true",
            cache_ttl=int(os.environ.get("CACHE_TTL", "86400")),
            cache_dir=os.environ.get("CACHE_DIR", os.path.expanduser("~/.cache/emr-pre-defense")),
            default_engine=os.environ.get("DEFAULT_ENGINE", "auto"),
            default_output_format=os.environ.get("DEFAULT_OUTPUT_FORMAT", "terminal"),
        )


# 全局配置实例
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """获取全局配置实例"""
    global _config
    if _config is None:
        _config = AppConfig.from_env()
    return _config


def reload_config() -> AppConfig:
    """重新加载配置"""
    global _config
    _config = AppConfig.from_env()
    return _config
