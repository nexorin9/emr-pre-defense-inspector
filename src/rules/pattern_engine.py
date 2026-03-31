"""Pattern Rule Engine - 基于正则表达式的规则检测引擎

通过预定义的正则表达式模式检测病历中的异常和违规。
不依赖外部 API，纯本地运行。
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from ..models import CritiqueItem, RiskLevel


@dataclass
class PatternMatch:
    """正则模式匹配结果"""
    dimension: str
    pattern_name: str
    pattern: str
    matched: bool
    match_text: str = ""
    location: str = ""
    confidence: float = 0.5
    risk_level: str = "medium"  # 风险等级：high, medium, low


class PatternRule:
    """正则规则定义"""

    def __init__(
        self,
        dimension: str,
        name: str,
        pattern: str,
        risk_level: RiskLevel,
        base_confidence: float = 0.7,
        description: str = "",
        suggestion: str = "",
        flags: int = 0,
    ):
        self.dimension = dimension
        self.name = name
        self.pattern = pattern
        self.risk_level = risk_level
        self.base_confidence = base_confidence
        self.description = description
        self.suggestion = suggestion
        self.flags = flags
        self._compiled = re.compile(pattern, flags) if flags else re.compile(pattern)

    def match(self, text: str) -> Optional[re.Match]:
        """在文本中查找匹配"""
        return self._compiled.search(text)

    def get_match_context(self, text: str, match: re.Match, context_chars: int = 50) -> Tuple[str, str]:
        """获取匹配的上下文"""
        start = max(0, match.start() - context_chars)
        end = min(len(text), match.end() + context_chars)
        context = text[start:end]

        if start > 0:
            context = "..." + context
        if end < len(text):
            context = context + "..."

        lines_before = text[:match.start()].count("\n")
        location = f"第{lines_before + 1}行"

        return context, location


class PatternRuleEngine:
    """基于正则表达式的规则引擎"""

    # 预定义模式规则
    DEFAULT_RULES: List[PatternRule] = [
        # 诊断依据相关模式
        PatternRule(
            dimension="diagnosis_evidence",
            name="诊断依据不明确",
            pattern=r"诊断[：:]\s*[^\s]+",  # 诊断后无具体依据
            risk_level=RiskLevel.HIGH,
            base_confidence=0.75,
            description="诊断后缺少具体依据描述",
            suggestion="应补充诊断的具体依据，包括病史、体格检查、辅助检查结果等。",
        ),
        PatternRule(
            dimension="diagnosis_evidence",
            name="缺少鉴别诊断",
            pattern=r"鉴别诊断[：:]\s*(无|未|略|空|$|\n)",
            risk_level=RiskLevel.HIGH,
            base_confidence=0.85,
            description="鉴别诊断缺失或过于简略",
            suggestion="应详细列出需要鉴别的疾病及鉴别要点。",
        ),

        # 用药相关模式
        PatternRule(
            dimension="medication_match",
            name="用药剂量不明确",
            pattern=r"用药[：:]\s*[^\s,，]+(?![剂量用法日])",  # 用药后无剂量
            risk_level=RiskLevel.HIGH,
            base_confidence=0.8,
            description="药物使用缺少剂量说明",
            suggestion="应明确写出药物剂量、用法、疗程等信息。",
        ),
        PatternRule(
            dimension="medication_match",
            name="用药与诊断不匹配",
            pattern=r"(诊断|印象)[：:]\s*([^(]+?)\s*[。；]\s*(用药|药物|治疗)[：:]\s*([^(]+?)\s*[。；]",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.7,
            description="用药与诊断的关联性不明确",
            suggestion="应说明用药与诊断之间的对应关系。",
            flags=re.DOTALL,
        ),

        # 病历时限相关模式
        PatternRule(
            dimension="time_compliance",
            name="入院记录超时",
            pattern=r"入院时间[：:]\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.6,
            description="入院记录需在规定时限内完成",
            suggestion="请确认入院记录是否在24小时内完成。",
        ),
        PatternRule(
            dimension="time_compliance",
            name="首次病程超时",
            pattern=r"首次病程[：:]\s*",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.65,
            description="首次病程记录需在8小时内完成",
            suggestion="请确认首次病程是否在规定时限内完成。",
        ),

        # 知情同意相关模式
        PatternRule(
            dimension="informed_consent",
            name="知情同意缺失",
            pattern=r"(手术|麻醉|有创|输血|特殊检查)[^。]*?[。](?!.*同意)",
            risk_level=RiskLevel.HIGH,
            base_confidence=0.9,
            description="涉及有创操作但未提及知情同意",
            suggestion="应完善知情同意手续，包括手术知情同意书、麻醉知情同意书等。",
        ),
        PatternRule(
            dimension="informed_consent",
            name="仅有家属签字",
            pattern=r"家属签字[：:].*?(?=\n|$)",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.7,
            description="仅见家属签字，需确认患者民事行为能力",
            suggestion="如患者本人具备完全民事行为能力，应由患者本人签字确认。",
        ),

        # 异常结果处理模式
        PatternRule(
            dimension="abnormal_result_handling",
            name="异常结果无处理",
            pattern=r"(异常|危急值)[^。]*?[。；](?!.*处理|.*分析|.*复查|.*会诊)",
            risk_level=RiskLevel.HIGH,
            base_confidence=0.85,
            description="异常检查检验结果无后续处理说明",
            suggestion="发现异常结果应及时分析原因并给予处理，同时在病程记录中体现。",
        ),
        PatternRule(
            dimension="abnormal_result_handling",
            name="异常结果未追踪",
            pattern=r"异常[：:]\s*[^\s]+(?:\s*[，；]\s*[^\s]+)*\s*$",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.7,
            description="异常结果未说明追踪检查计划",
            suggestion="应制定异常结果的追踪复查计划。",
        ),

        # 关键节点完整性模式
        PatternRule(
            dimension="key_node_completeness",
            name="手术记录缺失",
            pattern=r"(手术|术后)[^。]*?[。](?!.*手术记录)",
            risk_level=RiskLevel.HIGH,
            base_confidence=0.85,
            description="提到手术但缺少手术记录",
            suggestion="应完整书写手术记录，包括手术方式、术中所见、术后诊断等。",
        ),
        PatternRule(
            dimension="key_node_completeness",
            name="抢救记录缺失",
            pattern=r"(抢救)[^。]*?[。](?!.*抢救记录)",
            risk_level=RiskLevel.HIGH,
            base_confidence=0.9,
            description="提到抢救但缺少抢救记录",
            suggestion="应详细书写抢救记录，包括抢救时间、抢救措施、抢救结果等。",
        ),

        # 病程记录及时性模式
        PatternRule(
            dimension="progress_timeliness",
            name="病程记录间隔过长",
            pattern=r"病程记录[：:]\s*[\d零一二三四五六七八九十]+[天日]",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.65,
            description="病程记录时间间隔可能过长",
            suggestion="对于住院患者，应根据病情变化及时记录病程，危重患者应每日记录。",
        ),
        PatternRule(
            dimension="progress_timeliness",
            name="无病情变化记录",
            pattern=r"(病情变化|症状变化)[：:]\s*(无|未|略|空|$|\n)",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.7,
            description="病情变化描述缺失",
            suggestion="应如实记录患者病情变化情况。",
        ),

        # 检查检验关联模式
        PatternRule(
            dimension="exam_correlation",
            name="检查结果未分析",
            pattern=r"(检查|检验)[^。]*?结果[：:]\s*[^\s。]+[。](?!.*分析|.*意义|.*符合)",
            risk_level=RiskLevel.MEDIUM,
            base_confidence=0.7,
            description="检查检验结果缺少分析说明",
            suggestion="应对检查检验结果进行分析，说明其临床意义。",
        ),
        PatternRule(
            dimension="exam_correlation",
            name="检查与诊断脱节",
            pattern=r"诊断[：:]\s*[^\n]+[。；](?!.*检查|.*检验|.*结果)",
            risk_level=RiskLevel.LOW,
            base_confidence=0.5,
            description="诊断与检查检验结果关联不明确",
            suggestion="诊断应有检查检验结果支持，建议补充说明。",
        ),
    ]

    def __init__(self, rules: Optional[List[PatternRule]] = None):
        """
        初始化正则模式规则引擎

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
        分析病历文本，检测模式违规

        Args:
            text: 病历文本
            dimensions: 要检查的维度列表，None 表示全部
            confidence_threshold: 置信度阈值

        Returns:
            质疑项列表
        """
        critiques = []

        # 过滤规则
        rules_to_check = self.rules
        if dimensions:
            rules_to_check = [r for r in self.rules if r.dimension in dimensions]

        for rule in rules_to_check:
            matches = self._check_rule(text, rule)
            for match in matches:
                if match.confidence >= confidence_threshold:
                    critique = self._create_critique(text, match)
                    if critique:
                        critiques.append(critique)

        return critiques

    def _check_rule(self, text: str, rule: PatternRule) -> List[PatternMatch]:
        """检查单条规则"""
        matches = []
        match_obj = rule.match(text)

        if match_obj:
            context, location = rule.get_match_context(text, match_obj)
            matches.append(PatternMatch(
                dimension=rule.dimension,
                pattern_name=rule.name,
                pattern=rule.pattern,
                matched=True,
                match_text=context,
                location=location,
                confidence=rule.base_confidence,
                risk_level=rule.risk_level.value,
            ))

        return matches

    def _create_critique(self, text: str, match: PatternMatch) -> Optional[CritiqueItem]:
        """从匹配结果创建质疑项"""
        # 找到对应的规则获取建议
        rule = self._find_rule(match.pattern_name)
        if not rule:
            return None

        return CritiqueItem(
            dimension=match.dimension,
            risk_level=match.risk_level,
            quote=match.match_text,
            location=match.location,
            suggestion=rule.suggestion,
            confidence=match.confidence,
        )

    def _find_rule(self, pattern_name: str) -> Optional[PatternRule]:
        """根据规则名称查找规则"""
        for rule in self.rules:
            if rule.name == pattern_name:
                return rule
        return None

    def check_specific_pattern(
        self,
        text: str,
        pattern_name: str,
    ) -> PatternMatch:
        """
        检查特定模式

        Args:
            text: 病历文本
            pattern_name: 模式名称

        Returns:
            模式匹配结果
        """
        rule = self._find_rule(pattern_name)
        if not rule:
            return PatternMatch(
                dimension="",
                pattern_name=pattern_name,
                pattern="",
                matched=False,
                confidence=0.0,
                risk_level="medium",
            )

        match_obj = rule.match(text)
        if match_obj:
            context, location = rule.get_match_context(text, match_obj)
            return PatternMatch(
                dimension=rule.dimension,
                pattern_name=rule.name,
                pattern=rule.pattern,
                matched=True,
                match_text=context,
                location=location,
                confidence=rule.base_confidence,
                risk_level=rule.risk_level.value,
            )
        else:
            return PatternMatch(
                dimension=rule.dimension,
                pattern_name=rule.name,
                pattern=rule.pattern,
                matched=False,
                confidence=0.0,
                risk_level=rule.risk_level.value,
            )

    def list_rules(self, dimension: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        列出所有规则

        Args:
            dimension: 按维度过滤，None 表示全部

        Returns:
            规则信息列表
        """
        rules_to_list = self.rules
        if dimension:
            rules_to_list = [r for r in self.rules if r.dimension == dimension]

        return [
            {
                "dimension": r.dimension,
                "name": r.name,
                "description": r.description,
                "risk_level": r.risk_level.value,
                "confidence": r.base_confidence,
            }
            for r in rules_to_list
        ]


def create_pattern_engine(rules: Optional[List[PatternRule]] = None) -> PatternRuleEngine:
    """创建模式引擎的便捷函数"""
    return PatternRuleEngine(rules)