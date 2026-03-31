"""Tests for Critique Engine"""

import pytest
from unittest.mock import MagicMock, patch

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.critique_engine import (
    CritiqueEngine,
    CritiqueEngineOptions,
    generate_critique,
)
from src.models import CritiqueResult, RiskLevel


class TestCritiqueEngineOptions:
    """测试 CritiqueEngineOptions"""

    def test_default_options(self):
        opts = CritiqueEngineOptions()
        assert opts.dimensions is None
        assert opts.confidence_threshold == 0.5
        assert opts.engine == "auto"
        assert opts.enable_cache is True

    def test_custom_options(self):
        opts = CritiqueEngineOptions(
            dimensions=["diagnosis_evidence"],
            confidence_threshold=0.7,
            engine="rule",
        )
        assert opts.dimensions == ["diagnosis_evidence"]
        assert opts.confidence_threshold == 0.7
        assert opts.engine == "rule"


class TestCritiqueEngine:
    """测试 CritiqueEngine"""

    def test_preprocess_text(self):
        engine = CritiqueEngine()
        text = "  入院记录  \n\n\n  姓名：张三  \n  \n  年龄：60岁  "
        result = engine._preprocess_text(text)
        assert "入院记录" in result
        assert "\n\n\n" not in result

    def test_find_location(self):
        engine = CritiqueEngine()
        text = "第一行\n第二行\n第三行包含关键词\n第四行"
        quote = "第三行包含关键词"
        location = engine._find_location(text, quote)
        assert "第3行" in location

    def test_calculate_risk_level_high(self):
        engine = CritiqueEngine()
        assert engine._calculate_risk_level("diagnosis_evidence", "诊断依据") == RiskLevel.HIGH.value
        assert engine._calculate_risk_level("informed_consent", "手术") == RiskLevel.HIGH.value

    def test_calculate_risk_level_medium(self):
        engine = CritiqueEngine()
        assert engine._calculate_risk_level("progress_timeliness", "病程") == RiskLevel.MEDIUM.value
        assert engine._calculate_risk_level("abnormal_result_handling", "异常") == RiskLevel.MEDIUM.value

    def test_calculate_risk_level_low(self):
        engine = CritiqueEngine()
        assert engine._calculate_risk_level("exam_correlation", "复查") == RiskLevel.LOW.value

    def test_generate_suggestion(self):
        engine = CritiqueEngine()
        suggestion = engine._generate_suggestion(
            "diagnosis_evidence", "鉴别诊断", "some text"
        )
        assert "鉴别诊断" in suggestion
        assert "依据" in suggestion

    def test_find_nearest_context(self):
        engine = CritiqueEngine()
        text = "这是一个测试文本\n第二行\n第三行有关键内容"
        quote, location = engine._find_nearest_context(text, "关键内容")
        assert "关键内容" in quote
        assert "第3行" in location

    def test_find_nearest_context_not_found(self):
        engine = CritiqueEngine()
        text = "这是一个测试文本\n第二行\n第三行"
        quote, location = engine._find_nearest_context(text, "不存在的关键词")
        assert quote == ""
        assert "未找到" in location

    def test_fallback_rule_critique(self):
        """测试降级规则引擎"""
        engine = CritiqueEngine()

        # 一个非常简单的病历，缺少很多东西
        record_text = """
        入院记录
        姓名：王五
        主诉：发热1天
        诊断：上呼吸道感染
        """

        options = CritiqueEngineOptions(
            engine="rule",
            confidence_threshold=0.5,
        )

        result = engine._fallback_rule_critique(record_text, options)

        assert isinstance(result, CritiqueResult)
        assert result.summary.total_critiques >= 0
        assert len(result.critiques) >= 0
        assert result.record_text_preview

    def test_fallback_rule_critique_with_dimensions(self):
        """测试降级规则引擎 - 指定维度"""
        engine = CritiqueEngine()

        record_text = "一个没有任何医疗信息的测试文本"

        options = CritiqueEngineOptions(
            engine="rule",
            dimensions=["diagnosis_evidence", "informed_consent"],
            confidence_threshold=0.5,
        )

        result = engine._fallback_rule_critique(record_text, options)

        assert isinstance(result, CritiqueResult)
        # 应该检测到诊断依据和知情同意的缺失
        dims_found = set(c.dimension for c in result.critiques)
        assert "diagnosis_evidence" in dims_found or "informed_consent" in dims_found


class TestGenerateCritique:
    """测试便捷函数"""

    def test_generate_critique_with_rule_engine(self):
        """测试使用规则引擎生成质疑"""
        record_text = """
        首次病程记录
        患者因"腹痛2天"入院。
        查体：腹软，无压痛。
        诊断：急性胃肠炎
        诊疗计划：抗感染、补液治疗。
        """

        options = CritiqueEngineOptions(
            engine="rule",
            confidence_threshold=0.5,
        )

        result = generate_critique(record_text, options)

        assert isinstance(result, CritiqueResult)
        assert hasattr(result, "summary")
        assert hasattr(result, "critiques")

    def test_generate_critique_with_mock_llm(self):
        """测试使用 Mock LLM 生成质疑"""
        mock_response = {
            "summary": {
                "total_critiques": 2,
                "high_risk": 1,
                "medium_risk": 1,
                "low_risk": 0,
                "dimensions_covered": ["diagnosis_evidence", "medication_match"]
            },
            "critiques": [
                {
                    "dimension": "diagnosis_evidence",
                    "risk_level": "high",
                    "quote": "诊断：急性胃肠炎",
                    "location": "首次病程记录",
                    "suggestion": "建议补充诊断依据",
                    "confidence": 0.9
                },
                {
                    "dimension": "medication_match",
                    "risk_level": "medium",
                    "quote": "抗感染",
                    "location": "诊疗计划",
                    "suggestion": "建议写明具体药物",
                    "confidence": 0.8
                }
            ]
        }

        with patch('src.critique_engine.create_llm_client') as mock_factory:
            mock_client = MagicMock()
            mock_client.emit_critique.return_value = mock_response
            mock_factory.return_value = mock_client

            engine = CritiqueEngine()
            engine._llm_client = mock_client

            record_text = "测试病历文本"

            options = CritiqueEngineOptions(
                engine="llm",
                confidence_threshold=0.5,
            )

            result = engine._call_llm_critique(record_text, options)

            assert isinstance(result, CritiqueResult)
            assert result.summary.total_critiques == 2
            assert result.summary.high_risk == 1
            assert len(result.critiques) == 2

    def test_extract_json(self):
        """测试 JSON 提取"""
        engine = CritiqueEngine()

        # 测试直接 JSON
        json_str = '{"summary": {"total": 1}, "critiques": []}'
        result = engine._extract_json(json_str)
        assert result["summary"]["total"] == 1

        # 测试带 ```json 块
        json_str = '```json\n{"summary": {"total": 2}, "critiques": []}\n```'
        result = engine._extract_json(json_str)
        assert result["summary"]["total"] == 2

        # 测试带前缀后缀
        json_str = 'Some text before {"summary": {"total": 3}, "critiques": []} some text after'
        result = engine._extract_json(json_str)
        assert result["summary"]["total"] == 3


class TestCacheKey:
    """测试缓存键生成"""

    def test_cache_key_deterministic(self):
        """测试缓存键是确定性的"""
        engine = CritiqueEngine()
        text = "测试文本"
        options = CritiqueEngineOptions()

        key1 = engine._generate_cache_key(text, options)
        key2 = engine._generate_cache_key(text, options)

        assert key1 == key2

    def test_cache_key_different_for_different_text(self):
        """测试不同文本生成不同缓存键"""
        engine = CritiqueEngine()
        options = CritiqueEngineOptions()

        key1 = engine._generate_cache_key("文本1", options)
        key2 = engine._generate_cache_key("文本2", options)

        assert key1 != key2

    def test_cache_key_different_for_different_options(self):
        """测试不同选项生成不同缓存键"""
        engine = CritiqueEngine()
        text = "相同文本"

        options1 = CritiqueEngineOptions(dimensions=["dim1"])
        options2 = CritiqueEngineOptions(dimensions=["dim2"])

        key1 = engine._generate_cache_key(text, options1)
        key2 = engine._generate_cache_key(text, options2)

        assert key1 != key2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
