"""Rules Engine - 规则引擎模块

提供基于规则（非 LLM）的病历质疑分析能力。
当 LLM 不可用时，作为降级方案使用。
"""

from .keyword_engine import KeywordRuleEngine, KeywordRule, RuleMatch
from .pattern_engine import PatternRuleEngine, PatternRule, PatternMatch

__all__ = [
    "KeywordRuleEngine",
    "KeywordRule",
    "RuleMatch",
    "PatternRuleEngine",
    "PatternRule",
    "PatternMatch",
]