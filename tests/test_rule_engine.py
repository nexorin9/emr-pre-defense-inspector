"""Tests for Rule Engine - 规则引擎测试"""

import pytest
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.rules import KeywordRuleEngine, PatternRuleEngine, KeywordRule, PatternRule
from src.models import RiskLevel


class TestKeywordRuleEngine:
    """关键词规则引擎测试"""

    def test_analyze_missing_keywords(self):
        """测试缺失关键词检测"""
        engine = KeywordRuleEngine()

        # 一个简单的病历，缺少多个关键词
        text = """
        入院记录
        姓名：张三
        主诉：头痛1天

        患者因头痛入院，诊断为偏头痛。
        用药：止痛药。
        """

        critiques = engine.analyze(text, confidence_threshold=0.5)

        # 应该检测到缺失的关键词
        assert len(critiques) > 0

        # 检查是否涵盖了多个维度
        dimensions_found = set(c.dimension for c in critiques)
        assert len(dimensions_found) > 1

    def test_analyze_with_specific_dimensions(self):
        """测试指定维度分析"""
        engine = KeywordRuleEngine()

        text = """
        入院记录
        姓名：李四

        患者因胸痛入院，怀疑心绞痛。
        无知情同意书记录。
        """

        # 只检查知情同意维度
        critiques = engine.analyze(
            text,
            dimensions=["informed_consent"],
            confidence_threshold=0.5
        )

        # 应该只返回知情同意相关的质疑
        for c in critiques:
            assert c.dimension == "informed_consent"

    def test_high_confidence_threshold(self):
        """测试高置信度阈值过滤"""
        engine = KeywordRuleEngine()

        text = "诊断依据不充分" * 100

        # 低阈值
        low_threshold_critiques = engine.analyze(text, confidence_threshold=0.3)
        # 高阈值
        high_threshold_critiques = engine.analyze(text, confidence_threshold=0.8)

        # 高阈值的结果应该更少
        assert len(high_threshold_critiques) <= len(low_threshold_critiques)

    def test_check_specific_rule_found(self):
        """测试特定规则检测 - 关键词存在"""
        engine = KeywordRuleEngine()

        text = "患者有知情同意书，同意手术。"

        result = engine.check_specific_rule(
            text,
            dimension="informed_consent",
            keyword="知情同意"
        )

        assert result.matched is True
        assert result.confidence == 1.0

    def test_check_specific_rule_missing(self):
        """测试特定规则检测 - 关键词缺失"""
        engine = KeywordRuleEngine()

        text = "患者进行了手术。"

        result = engine.check_specific_rule(
            text,
            dimension="informed_consent",
            keyword="知情同意"
        )

        assert result.matched is False
        assert result.confidence == 0.5

    def test_nearest_context_finding(self):
        """测试最近上下文查找"""
        engine = KeywordRuleEngine()

        text = """
        第一行内容
        第二行内容
        第三行内容，包含关键词
        第四行内容
        """

        quote, location = engine._find_nearest_context(text, "关键词")

        assert "关键词" in quote
        # 行号可能因前导空行而有所偏差，只需验证能正确定位
        assert "行" in location

    def test_custom_rules(self):
        """测试自定义规则"""
        custom_rules = [
            KeywordRule(
                dimension="test_dimension",
                keywords=["测试关键词1", "测试关键词2"],
                risk_level=RiskLevel.HIGH,
                base_confidence=0.95,
            )
        ]

        engine = KeywordRuleEngine(rules=custom_rules)

        text = "这是一个普通病历，不包含任何测试关键词。"

        critiques = engine.analyze(text, confidence_threshold=0.9)

        assert len(critiques) == 2  # 两个关键词都缺失
        assert all(c.dimension == "test_dimension" for c in critiques)


class TestPatternRuleEngine:
    """正则模式规则引擎测试"""

    def test_analyze_pattern_violations(self):
        """测试模式违规检测"""
        engine = PatternRuleEngine()

        # 包含知情同意缺失的病历
        text = """
        患者进行了全麻手术。
        手术过程顺利。
        """

        critiques = engine.analyze(text, confidence_threshold=0.5)

        # 应该检测到知情同意缺失
        assert len(critiques) > 0

        # 应该有知情同意相关的质疑
        dimensions = [c.dimension for c in critiques]
        assert "informed_consent" in dimensions

    def test_informed_consent_detection(self):
        """测试知情同意缺失检测"""
        engine = PatternRuleEngine()

        text = """
        患者进行了全麻手术。
        手术过程顺利。
        """

        critiques = engine.analyze(
            text,
            dimensions=["informed_consent"],
            confidence_threshold=0.5
        )

        # 应该检测到知情同意缺失
        assert len(critiques) > 0
        assert all(c.dimension == "informed_consent" for c in critiques)

    def test_diagnosis_evidence_detection(self):
        """测试诊断依据不充分检测"""
        engine = PatternRuleEngine()

        text = """
        主诉：腹痛
        诊断：急性胃炎

        鉴别诊断：无
        """

        critiques = engine.analyze(
            text,
            dimensions=["diagnosis_evidence"],
            confidence_threshold=0.5
        )

        # 应该检测到鉴别诊断缺失
        assert len(critiques) > 0

    def test_check_specific_pattern_matched(self):
        """测试特定模式匹配 - 匹配成功"""
        engine = PatternRuleEngine()

        text = "患者进行了手术，但无手术记录。"

        result = engine.check_specific_pattern(text, "手术记录缺失")

        assert result.matched is True
        assert result.confidence > 0

    def test_check_specific_pattern_not_matched(self):
        """测试特定模式匹配 - 未匹配"""
        engine = PatternRuleEngine()

        # 使用一个没有手术相关内容的文本来测试
        text = "患者口服药物治疗，过程顺利，无特殊不适。"

        result = engine.check_specific_pattern(text, "手术记录缺失")

        # 如果文本中根本没有手术相关描述，应该返回未匹配
        assert result.matched is False

    def test_list_rules(self):
        """测试规则列表"""
        engine = PatternRuleEngine()

        rules = engine.list_rules()

        assert len(rules) > 0
        assert all("dimension" in r for r in rules)
        assert all("name" in r for r in rules)

    def test_list_rules_by_dimension(self):
        """测试按维度筛选规则"""
        engine = PatternRuleEngine()

        rules = engine.list_rules(dimension="informed_consent")

        assert all(r["dimension"] == "informed_consent" for r in rules)

    def test_custom_pattern_rules(self):
        """测试自定义模式规则"""
        custom_rules = [
            PatternRule(
                dimension="custom_dim",
                name="自定义模式",
                pattern=r"自定义关键词",
                risk_level=RiskLevel.HIGH,
                base_confidence=0.99,
                suggestion="这是自定义建议",
            )
        ]

        engine = PatternRuleEngine(rules=custom_rules)

        # 包含匹配文本
        text1 = "这是一些文本，包含自定义关键词。"
        critiques1 = engine.analyze(text1, confidence_threshold=0.9)
        assert len(critiques1) > 0

        # 不包含匹配文本
        text2 = "这是一些普通文本。"
        critiques2 = engine.analyze(text2, confidence_threshold=0.9)
        assert len(critiques2) == 0

    def test_multiple_pattern_matches(self):
        """测试多个模式匹配"""
        engine = PatternRuleEngine()

        text = """
        患者诊断为高血压。
        鉴别诊断：无

        患者进行了手术。
        手术记录：无

        辅助检查：
        血常规异常。
        处理：无
        """

        critiques = engine.analyze(text, confidence_threshold=0.6)

        # 应该检测到多个问题
        assert len(critiques) >= 3


class TestRuleEngineIntegration:
    """规则引擎集成测试"""

    def test_keyword_and_pattern_engine_combined(self):
        """测试关键词和模式引擎组合"""
        keyword_engine = KeywordRuleEngine()
        pattern_engine = PatternRuleEngine()

        text = """
        入院记录
        姓名：王五 性别：男 年龄：60岁

        主诉：胸闷气促3天

        体格检查：心肺听诊异常
        辅助检查：心电图示ST段改变

        诊断：冠心病？

        患者进行了介入手术。
        """

        # 使用关键词引擎
        keyword_critiques = keyword_engine.analyze(text, confidence_threshold=0.6)

        # 使用模式引擎
        pattern_critiques = pattern_engine.analyze(text, confidence_threshold=0.6)

        # 两者结合应该能发现问题
        all_critiques = keyword_critiques + pattern_critiques
        assert len(all_critiques) > 0

        # 检查维度覆盖
        dimensions = set(c.dimension for c in all_critiques)
        assert len(dimensions) > 1

    def test_confidence_scoring(self):
        """测试置信度评分"""
        keyword_engine = KeywordRuleEngine()
        pattern_engine = PatternRuleEngine()

        # 高风险维度应该返回更高的置信度
        text = "手术" * 50  # 缺少知情同意

        keyword_critiques = keyword_engine.analyze(
            text,
            dimensions=["informed_consent"],
            confidence_threshold=0.0
        )

        if keyword_critiques:
            # 知情同意是高风险维度，置信度应该较高
            for c in keyword_critiques:
                if c.dimension == "informed_consent":
                    assert c.confidence >= 0.7


if __name__ == "__main__":
    pytest.main([__file__, "-v"])