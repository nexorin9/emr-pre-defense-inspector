"""Tests for cache module"""
import json
import os
import tempfile
import time
import pytest
from pathlib import Path

from src.cache import CacheManager, DEFAULT_CACHE_DIR, DEFAULT_TTL


class TestCacheManager:
    """Test CacheManager"""

    @pytest.fixture
    def temp_cache_dir(self):
        """创建临时缓存目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def cache_manager(self, temp_cache_dir):
        """创建使用临时目录的缓存管理器"""
        return CacheManager(cache_dir=temp_cache_dir, default_ttl=60)

    def test_init_creates_cache_dir(self, temp_cache_dir):
        """测试初始化时创建缓存目录"""
        cache_dir = os.path.join(temp_cache_dir, "new_cache")
        manager = CacheManager(cache_dir=cache_dir)
        assert os.path.exists(cache_dir)

    def test_generate_cache_key(self, cache_manager):
        """测试缓存键生成"""
        text1 = "病历内容1"
        text2 = "病历内容2"

        key1 = cache_manager._generate_cache_key(text1)
        key2 = cache_manager._generate_cache_key(text2)
        key1_again = cache_manager._generate_cache_key(text1)

        # 相同文本产生相同 key
        assert key1 == key1_again
        # 不同文本产生不同 key
        assert key1 != key2
        # key 应该是 SHA256 长度
        assert len(key1) == 64

    def test_generate_cache_key_with_options(self, cache_manager):
        """测试带选项的缓存键生成"""
        text = "病历内容"

        # 不同维度产生不同 key
        key1 = cache_manager._generate_cache_key(text, dimensions=["diagnosis_evidence"])
        key2 = cache_manager._generate_cache_key(text, dimensions=["medication_match"])
        assert key1 != key2

        # 不同置信度产生不同 key
        key3 = cache_manager._generate_cache_key(text, confidence_threshold=0.3)
        key4 = cache_manager._generate_cache_key(text, confidence_threshold=0.9)
        assert key3 != key4

        # 不同引擎产生不同 key
        key5 = cache_manager._generate_cache_key(text, engine="llm")
        key6 = cache_manager._generate_cache_key(text, engine="rule")
        assert key5 != key6

        # 不同模型产生不同 key
        key7 = cache_manager._generate_cache_key(text, model_name="gpt-4o")
        key8 = cache_manager._generate_cache_key(text, model_name="claude-3-5-sonnet")
        assert key7 != key8

    def test_get_cached_returns_none_for_missing(self, cache_manager):
        """测试缓存不存在时返回 None"""
        result = cache_manager.get_cached("不存在的病历内容")
        assert result is None

    def test_set_and_get_cached(self, cache_manager):
        """测试设置和获取缓存"""
        text = "这是一份测试病历内容"
        result_data = {
            "summary": {
                "total_critiques": 3,
                "high_risk": 1,
                "medium_risk": 1,
                "low_risk": 1,
                "dimensions_covered": ["diagnosis_evidence"],
            },
            "critiques": [],
        }

        # 设置缓存
        success = cache_manager.set_cached(text, result_data)
        assert success is True

        # 获取缓存
        cached = cache_manager.get_cached(text)
        assert cached is not None
        assert cached["summary"]["total_critiques"] == 3

    def test_cached_data_structure(self, cache_manager):
        """测试缓存数据结构"""
        text = "测试病历"
        result_data = {"summary": {"total_critiques": 1}, "critiques": []}

        cache_manager.set_cached(text, result_data)
        cached = cache_manager.get_cached(text)

        # get_cached 返回的是 result 部分（不包括 _meta）
        assert cached["summary"]["total_critiques"] == 1

    def test_cache_expiration(self, temp_cache_dir):
        """测试缓存过期"""
        # 创建 TTL 为 1 秒的缓存管理器
        cache_manager = CacheManager(cache_dir=temp_cache_dir, default_ttl=1)

        text = "测试过期病历"
        result_data = {"summary": {"total_critiques": 1}, "critiques": []}

        cache_manager.set_cached(text, result_data)

        # 立即获取应该命中
        cached = cache_manager.get_cached(text)
        assert cached is not None

        # 等待过期
        time.sleep(1.5)

        # 过期后获取应该返回 None
        cached = cache_manager.get_cached(text)
        assert cached is None

    def test_clear_expired(self, temp_cache_dir):
        """测试清理过期缓存"""
        cache_manager = CacheManager(cache_dir=temp_cache_dir, default_ttl=1)

        # 设置缓存
        cache_manager.set_cached("病历1", {"summary": {}}, ttl=1)
        cache_manager.set_cached("病历2", {"summary": {}}, ttl=60)

        # 等待过期
        time.sleep(1.5)

        # 清理过期缓存
        count = cache_manager.clear_expired()

        # 应该只清理 1 个
        assert count == 1

        # 病历2 应该还在
        cached2 = cache_manager.get_cached("病历2")
        assert cached2 is not None

        # 病历1 应该被删除
        cached1 = cache_manager.get_cached("病历1")
        assert cached1 is None

    def test_clear_all(self, temp_cache_dir):
        """测试清理所有缓存"""
        cache_manager = CacheManager(cache_dir=temp_cache_dir, default_ttl=60)

        # 设置多个缓存
        cache_manager.set_cached("病历1", {"summary": {}})
        cache_manager.set_cached("病历2", {"summary": {}})
        cache_manager.set_cached("病历3", {"summary": {}})

        # 清理所有
        count = cache_manager.clear_all()
        assert count == 3

        # 验证都删除了
        assert cache_manager.get_cached("病历1") is None
        assert cache_manager.get_cached("病历2") is None
        assert cache_manager.get_cached("病历3") is None

    def test_get_cache_info(self, temp_cache_dir):
        """测试获取缓存统计信息"""
        cache_manager = CacheManager(cache_dir=temp_cache_dir, default_ttl=60)

        # 无缓存时
        info = cache_manager.get_cache_info()
        assert info["total_files"] == 0
        assert info["total_size"] == 0

        # 添加缓存
        cache_manager.set_cached("病历1", {"summary": {}})

        info = cache_manager.get_cache_info()
        assert info["total_files"] == 1
        assert info["total_size"] > 0

    def test_get_cache_info_with_expired(self, temp_cache_dir):
        """测试获取缓存统计信息（包含过期）"""
        cache_manager = CacheManager(cache_dir=temp_cache_dir, default_ttl=1)

        cache_manager.set_cached("病历1", {"summary": {}}, ttl=1)
        cache_manager.set_cached("病历2", {"summary": {}}, ttl=60)

        # 等待过期
        time.sleep(1.5)

        info = cache_manager.get_cache_info()
        assert info["total_files"] == 2
        assert info["expired_count"] == 1

    def test_different_texts_different_keys(self, cache_manager):
        """测试不同文本产生不同缓存"""
        texts = [
            "患者男，45岁，主诉头痛3天。",
            "患者女，38岁，主诉发热2天。",
            "患者男，60岁，主诉胸闷1周。",
        ]

        keys = [cache_manager._generate_cache_key(t) for t in texts]
        # 所有 key 应该都不相同
        assert len(set(keys)) == len(keys)

    def test_empty_text(self, cache_manager):
        """测试空文本"""
        text = ""
        result_data = {"summary": {"total_critiques": 0}, "critiques": []}

        cache_manager.set_cached(text, result_data)
        cached = cache_manager.get_cached(text)

        assert cached is not None
        assert cached["summary"]["total_critiques"] == 0

    def test_special_characters_in_text(self, cache_manager):
        """测试文本中包含特殊字符"""
        text = "患者主诉：\"头痛、发热\"。体温：38.5°C。\n既往史：无。"
        result_data = {"summary": {"total_critiques": 1}, "critiques": []}

        cache_manager.set_cached(text, result_data)
        cached = cache_manager.get_cached(text)

        assert cached is not None
        assert cached["summary"]["total_critiques"] == 1

    def test_long_text(self, cache_manager):
        """测试长文本"""
        # 创建很长的病历文本
        text = "病史：\n" + "\n".join([f"第{i}行记录" for i in range(1000)])
        result_data = {"summary": {"total_critiques": 5}, "critiques": []}

        cache_manager.set_cached(text, result_data)
        cached = cache_manager.get_cached(text)

        assert cached is not None
        assert cached["summary"]["total_critiques"] == 5


class TestGetCacheManager:
    """Test global cache manager instance"""

    def test_get_cache_manager_creates_instance(self):
        """测试获取全局缓存管理器"""
        from src.cache import get_cache_manager
        manager = get_cache_manager()
        assert manager is not None
        assert isinstance(manager, CacheManager)

    def test_get_cache_manager_returns_same_instance(self):
        """测试返回相同的实例"""
        from src.cache import get_cache_manager, _default_cache_manager

        # 清除全局实例以进行测试
        import src.cache
        src.cache._default_cache_manager = None

        manager1 = get_cache_manager()
        manager2 = get_cache_manager()

        assert manager1 is manager2
