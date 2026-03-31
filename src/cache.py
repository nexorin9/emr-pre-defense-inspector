"""Cache Manager - 结果缓存管理

基于病历文本 hash 的本地缓存，避免重复调用 LLM API。
缓存目录：~/.cache/emr-pre-defense/
缓存策略：TTL 24小时（可配置）
"""

import hashlib
import json
import logging
import os
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# 默认缓存目录
DEFAULT_CACHE_DIR = os.path.expanduser("~/.cache/emr-pre-defense/")
DEFAULT_TTL = 86400  # 24小时


class CacheManager:
    """缓存管理器

    基于病历文本内容的 hash 实现本地缓存，
    支持 TTL 过期策略。
    """

    def __init__(self, cache_dir: str = DEFAULT_CACHE_DIR, default_ttl: int = DEFAULT_TTL):
        """
        初始化缓存管理器

        Args:
            cache_dir: 缓存目录路径
            default_ttl: 默认 TTL（秒），默认 24 小时
        """
        self.cache_dir = cache_dir
        self.default_ttl = default_ttl
        self._ensure_cache_dir()

    def _ensure_cache_dir(self) -> None:
        """确保缓存目录存在"""
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir, exist_ok=True)
            logger.info(f"创建缓存目录: {self.cache_dir}")

    def _generate_cache_key(self, text: str, dimensions: Optional[list] = None,
                           confidence_threshold: float = 0.5,
                           engine: str = "auto",
                           model_name: Optional[str] = None) -> str:
        """
        生成缓存键

        Args:
            text: 病历文本内容
            dimensions: 指定维度列表
            confidence_threshold: 置信度阈值
            engine: 引擎类型
            model_name: 模型名称

        Returns:
            SHA256 hash 作为缓存键
        """
        key_parts = [
            text,
            ",".join(sorted(dimensions or [])),
            str(confidence_threshold),
            engine,
            model_name or "",
        ]
        key_str = "|".join(key_parts)
        return hashlib.sha256(key_str.encode()).hexdigest()

    def _get_cache_path(self, cache_key: str) -> str:
        """获取缓存文件路径"""
        return os.path.join(self.cache_dir, f"{cache_key}.json")

    def get_cached(self, text: str, dimensions: Optional[list] = None,
                   confidence_threshold: float = 0.5,
                   engine: str = "auto",
                   model_name: Optional[str] = None) -> Optional[dict]:
        """
        获取缓存的质疑结果

        Args:
            text: 病历文本内容
            dimensions: 指定维度列表
            confidence_threshold: 置信度阈值
            engine: 引擎类型
            model_name: 模型名称

        Returns:
            缓存的 CritiqueResult dict，如果缓存不存在或已过期返回 None
        """
        cache_key = self._generate_cache_key(text, dimensions, confidence_threshold, engine, model_name)
        cache_path = self._get_cache_path(cache_key)

        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 使用 created_at 检查过期（与 clear_expired 保持一致）
            meta = data.get("_meta", {})
            created_at = meta.get("created_at", 0)
            ttl = meta.get("ttl", self.default_ttl)

            if time.time() - created_at > ttl:
                logger.debug(f"缓存已过期: {cache_key[:8]}...")
                return None

            logger.info(f"缓存命中: {cache_key[:8]}...")
            return data.get("result")

        except FileNotFoundError:
            logger.debug(f"缓存不存在: {cache_key[:8]}...")
            return None
        except Exception as e:
            logger.warning(f"读取缓存失败: {e}")
            return None

    def set_cached(self, text: str, result: dict,
                   dimensions: Optional[list] = None,
                   confidence_threshold: float = 0.5,
                   engine: str = "auto",
                   model_name: Optional[str] = None,
                   ttl: Optional[int] = None) -> bool:
        """
        设置缓存

        Args:
            text: 病历文本内容
            result: CritiqueResult dict
            dimensions: 指定维度列表
            confidence_threshold: 置信度阈值
            engine: 引擎类型
            model_name: 模型名称
            ttl: 过期时间（秒），None 则使用默认值

        Returns:
            是否成功写入缓存
        """
        cache_key = self._generate_cache_key(text, dimensions, confidence_threshold, engine, model_name)
        cache_path = self._get_cache_path(cache_key)

        try:
            # 确保目录存在
            self._ensure_cache_dir()

            # 写入缓存文件，包含 metadata
            cache_data = {
                "_meta": {
                    "created_at": time.time(),
                    "ttl": ttl or self.default_ttl,
                    "cache_key": cache_key,
                },
                "result": result,
            }

            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)

            logger.info(f"缓存写入: {cache_key[:8]}...")
            return True

        except Exception as e:
            logger.warning(f"写入缓存失败: {e}")
            return False

    def clear_expired(self) -> int:
        """
        清理过期缓存

        Returns:
            清理的缓存文件数量
        """
        if not os.path.exists(self.cache_dir):
            return 0

        count = 0
        now = time.time()

        try:
            for filename in os.listdir(self.cache_dir):
                if not filename.endswith(".json"):
                    continue

                filepath = os.path.join(self.cache_dir, filename)
                if not os.path.isfile(filepath):
                    continue

                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        data = json.load(f)

                    meta = data.get("_meta", {})
                    created_at = meta.get("created_at", 0)
                    ttl = meta.get("ttl", self.default_ttl)

                    if now - created_at > ttl:
                        os.remove(filepath)
                        count += 1
                        logger.debug(f"删除过期缓存: {filename}")

                except Exception:
                    # 损坏的缓存文件也删除
                    try:
                        os.remove(filepath)
                        count += 1
                    except Exception:
                        pass

        except Exception as e:
            logger.warning(f"清理缓存失败: {e}")

        logger.info(f"清理了 {count} 个过期缓存")
        return count

    def clear_all(self) -> int:
        """
        清理所有缓存

        Returns:
            删除的缓存文件数量
        """
        if not os.path.exists(self.cache_dir):
            return 0

        count = 0
        try:
            for filename in os.listdir(self.cache_dir):
                if not filename.endswith(".json"):
                    continue

                filepath = os.path.join(self.cache_dir, filename)
                if os.path.isfile(filepath):
                    os.remove(filepath)
                    count += 1

        except Exception as e:
            logger.warning(f"清理所有缓存失败: {e}")

        logger.info(f"删除了 {count} 个缓存文件")
        return count

    def get_cache_info(self) -> dict:
        """
        获取缓存统计信息

        Returns:
            包含缓存统计信息的 dict
        """
        if not os.path.exists(self.cache_dir):
            return {
                "total_files": 0,
                "total_size": 0,
                "expired_count": 0,
            }

        total_files = 0
        total_size = 0
        expired_count = 0
        now = time.time()

        try:
            for filename in os.listdir(self.cache_dir):
                if not filename.endswith(".json"):
                    continue

                filepath = os.path.join(self.cache_dir, filename)
                if not os.path.isfile(filepath):
                    continue

                total_files += 1
                total_size += os.path.getsize(filepath)

                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        data = json.load(f)

                    meta = data.get("_meta", {})
                    created_at = meta.get("created_at", 0)
                    ttl = meta.get("ttl", self.default_ttl)

                    if now - created_at > ttl:
                        expired_count += 1

                except Exception:
                    pass

        except Exception as e:
            logger.warning(f"获取缓存信息失败: {e}")

        return {
            "total_files": total_files,
            "total_size": total_size,
            "expired_count": expired_count,
            "cache_dir": self.cache_dir,
        }

    @staticmethod
    def get_default_cache_dir() -> str:
        """获取默认缓存目录"""
        return DEFAULT_CACHE_DIR


# 全局默认缓存管理器实例
_default_cache_manager: Optional[CacheManager] = None


def get_cache_manager() -> CacheManager:
    """获取全局默认缓存管理器实例"""
    global _default_cache_manager
    if _default_cache_manager is None:
        _default_cache_manager = CacheManager()
    return _default_cache_manager