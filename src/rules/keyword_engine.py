"""Keyword Rule Engine - 基于关键词的规则检测引擎

通过检测病历文本中缺失的关键词来生成质疑。
不依赖外部 API，纯本地运行。
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..models import CritiqueItem, RiskLevel


@dataclass
class RuleMatch:
    """规则匹配结果"""
    dimension: str
    keyword: str
    matched: bool
    quote: str = ""
    location: str = ""
    confidence: float = 0.5
    match_type: str = "keyword"  # "keyword" or "pattern"
    risk_level: str = "medium"    # 风险等级：high, medium, low


@dataclass
class KeywordRule:
    """关键词规则定义"""
    dimension: str
    keywords: List[str]
    risk_level: RiskLevel
    base_confidence: float = 0.6
    negation_patterns: List[str] = field(default_factory=list)  # 否定模式，如"无xxx"


class KeywordRuleEngine:
    """基于关键词的规则引擎"""

    # 预定义规则集
    DEFAULT_RULES: List[KeywordRule] = [
        # 诊断依据充分性
        KeywordRule(
            dimension="diagnosis_evidence",
            keywords=["诊断", "依据", "病史", "体格检查", "辅助检查", "鉴别诊断"],
            risk_level=RiskLevel.HIGH,
            base_confidence=0.8,
        ),
        # 用药与诊断匹配
        KeywordRule(
            dimension="medication_match",
            keywords=["用药", "药物", "剂量", "用法", "疗程", "禁忌", "药品"],
            risk_level=RiskLevel.HIGH,
            base_confidence=0.75,
        ),
        # 病历时限合规
        KeywordRule(
            dimension="time_compliance",
            keywords=["入院", "首次病程", "24小时", "48小时", "查房记录"],
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.7,
        ),
        # 病程记录及时性
        KeywordRule(
            dimension="progress_timeliness",
            keywords=["病程", "病情变化", "诊疗", "记录", "查房", "会诊"],
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.65,
        ),
        # 关键节点完整
        KeywordRule(
            dimension="key_node_completeness",
            keywords=["抢救", "手术", "转科", "转院", "死亡", "出院", "入院"],
            risk_level=RiskLevel.HIGH,
            base_confidence=0.85,
        ),
        # 异常结果处理
        KeywordRule(
            dimension="abnormal_result_handling",
            keywords=["异常", "危急值", "处理", "复查", "分析", "会诊"],
            risk_level=RiskLevel.HIGH,
            base_confidence=0.8,
        ),
        # 知情同意完备
        KeywordRule(
            dimension="informed_consent",
            keywords=["知情同意", "手术", "麻醉", "有创", "特殊检查", "输血", "委托书"],
            risk_level=RiskLevel.HIGH,
            base_confidence=0.9,
        ),
        # 检查检验关联
        KeywordRule(
            dimension="exam_correlation",
            keywords=["检查", "检验", "结果", "关联", "追踪", "复查", "对照"],
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.65,
        ),
    ]

    def __init__(self, rules: Optional[List[KeywordRule]] = None):
        """
        初始化关键词规则引擎

        Args:
            rules: 自定义规则列表，None 则使用默认规则
        """
        self.rules = rules or self.DEFAULT_RULES

    def analyze(
        self,
        text: str,
        dimensions: Optional[List[str]] = None,
        confidence_threshold: float = 0.5,
    ) -> List[CritiqueItem]:
        """
        分析病历文本，检测缺失的关键词

        Args:
            text: 病历文本
            dimensions: 要检查的维度列表，None 表示全部
            confidence_threshold: 置信度阈值

        Returns:
            质疑项列表
        """
        critiques = []
        text_lower = text.lower()

        # 过滤规则
        rules_to_check = self.rules
        if dimensions:
            rules_to_check = [r for r in self.rules if r.dimension in dimensions]

        for rule in rules_to_check:
            # 检测关键词缺失
            missing_keywords = self._detect_missing_keywords(text, text_lower, rule)
            for match in missing_keywords:
                if match.confidence >= confidence_threshold:
                    critique = self._create_critique(text, match)
                    if critique:
                        critiques.append(critique)

        return critiques

    def _detect_missing_keywords(
        self,
        text: str,
        text_lower: str,
        rule: KeywordRule,
    ) -> List[RuleMatch]:
        """检测规则中缺失的关键词"""
        matches = []

        for keyword in rule.keywords:
            keyword_lower = keyword.lower()

            # 检查关键词是否存在
            if keyword_lower not in text_lower:
                # 检查是否有否定模式（如"无xxx"）
                has_negation = self._check_negation(text_lower, keyword_lower, rule.negation_patterns)

                if not has_negation:
                    # 关键词缺失
                    quote, location = self._find_nearest_context(text, keyword)
                    matches.append(RuleMatch(
                        dimension=rule.dimension,
                        keyword=keyword,
                        matched=False,
                        quote=quote or f"缺少「{keyword}」相关内容",
                        location=location,
                        confidence=rule.base_confidence,
                        match_type="keyword_missing",
                        risk_level=rule.risk_level.value,
                    ))

        return matches

    def _check_negation(self, text_lower: str, keyword_lower: str, negation_patterns: List[str]) -> bool:
        """检查是否存在否定模式"""
        for pattern in negation_patterns:
            # 查找"无+关键词"或"未+关键词"等模式
            negated = pattern.format(keyword=keyword_lower)
            if negated in text_lower:
                return True
        return False

    def _find_nearest_context(
        self,
        text: str,
        keyword: str,
        context_chars: int = 80,
    ) -> Tuple[str, str]:
        """找到关键词最近的上下文"""
        keywords_to_try = [
            keyword,
            keyword.replace("检查", "检验"),
            keyword.replace("检验", "检查"),
            keyword.replace("病情", "症状"),
            keyword.replace("症状", "病情"),
        ]

        for kw in keywords_to_try:
            kw_lower = kw.lower()
            idx = text.lower().find(kw_lower)
            if idx != -1:
                start = max(0, idx - context_chars)
                end = min(len(text), idx + len(kw) + context_chars)
                context = text[start:end]
                if start > 0:
                    context = "..." + context
                if end < len(text):
                    context = context + "..."

                # 计算行号
                lines_before = text[:idx].count("\n")
                location = f"第{lines_before + 1}行附近"

                return context, location

        return "", "未找到相关段落"

    def _create_critique(self, text: str, match: RuleMatch) -> Optional[CritiqueItem]:
        """从匹配结果创建质疑项"""
        suggestion = self._generate_suggestion(match.dimension, match.keyword, text)

        return CritiqueItem(
            dimension=match.dimension,
            risk_level=match.risk_level,
            quote=match.quote,
            location=match.location,
            suggestion=suggestion,
            confidence=match.confidence,
        )

    def _generate_suggestion(
        self,
        dimension: str,
        keyword: str,
        text: str,
    ) -> str:
        """生成修改建议"""
        suggestions = {
            "diagnosis_evidence": f"建议补充{keyword}相关依据，现有病历中未找到该内容。",
            "medication_match": f"用药与{keyword}的关联性描述不明确，建议补充说明。",
            "time_compliance": f"涉及{keyword}的时限要求，建议检查是否在规定时间内完成。",
            "progress_timeliness": f"病程中{keyword}相关记录不完整或不及时，建议补充。",
            "key_node_completeness": f"关键节点{keyword}的记录缺失，建议补充完整。",
            "abnormal_result_handling": f"发现{keyword}相关异常结果，建议补充处理措施和分析说明。",
            "informed_consent": f"知情同意相关（{keyword}）内容缺失或不完备，建议补充。",
            "exam_correlation": f"检查检验结果（{keyword}）与临床关联性描述不足，建议补充。",
        }

        return suggestions.get(
            dimension,
            f"建议补充{keyword}相关内容，确保病历完整准确。"
        )

    def check_specific_rule(
        self,
        text: str,
        dimension: str,
        keyword: str,
    ) -> RuleMatch:
        """
        检查特定规则

        Args:
            text: 病历文本
            dimension: 维度
            keyword: 关键词

        Returns:
            规则匹配结果
        """
        text_lower = text.lower()
        keyword_lower = keyword.lower()

        if keyword_lower in text_lower:
            quote, location = self._find_nearest_context(text, keyword)
            return RuleMatch(
                dimension=dimension,
                keyword=keyword,
                matched=True,
                quote=quote,
                location=location,
                confidence=1.0,
                match_type="keyword_found",
            )
        else:
            return RuleMatch(
                dimension=dimension,
                keyword=keyword,
                matched=False,
                quote=f"缺少「{keyword}」相关内容",
                location="未找到",
                confidence=0.5,
                match_type="keyword_missing",
            )


def create_keyword_engine(rules: Optional[List[KeywordRule]] = None) -> KeywordRuleEngine:
    """创建关键词引擎的便捷函数"""
    return KeywordRuleEngine(rules)