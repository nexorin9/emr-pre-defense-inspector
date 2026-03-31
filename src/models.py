"""Data Models - 数据模型定义"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class RiskLevel(str, Enum):
    """风险等级枚举"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class CritiqueDimension(str, Enum):
    """质疑维度枚举"""
    DIAGNOSIS_EVIDENCE = "diagnosis_evidence"          # 诊断依据充分性
    MEDICATION_MATCH = "medication_match"              # 用药与诊断匹配
    TIME_COMPLIANCE = "time_compliance"                # 病历时限合规
    PROGRESS_TIMELINESS = "progress_timeliness"       # 病程记录及时性
    KEY_NODE_COMPLETENESS = "key_node_completeness"    # 关键节点完整
    ABNORMAL_RESULT_HANDLING = "abnormal_result_handling"  # 异常结果处理
    INFORMED_CONSENT = "informed_consent"              # 知情同意完备
    EXAM_CORRELATION = "exam_correlation"              # 检查检验关联


@dataclass
class CritiqueItem:
    """单个质疑项"""
    dimension: str
    risk_level: str
    quote: str
    location: str
    suggestion: str
    confidence: float = 0.8

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dimension": self.dimension,
            "risk_level": self.risk_level,
            "quote": self.quote,
            "location": self.location,
            "suggestion": self.suggestion,
            "confidence": self.confidence,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CritiqueItem":
        return cls(
            dimension=data.get("dimension", ""),
            risk_level=data.get("risk_level", "medium"),
            quote=data.get("quote", ""),
            location=data.get("location", ""),
            suggestion=data.get("suggestion", ""),
            confidence=data.get("confidence", 0.8),
        )


@dataclass
class CritiqueSummary:
    """质疑摘要"""
    total_critiques: int = 0
    high_risk: int = 0
    medium_risk: int = 0
    low_risk: int = 0
    dimensions_covered: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_critiques": self.total_critiques,
            "high_risk": self.high_risk,
            "medium_risk": self.medium_risk,
            "low_risk": self.low_risk,
            "dimensions_covered": self.dimensions_covered,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CritiqueSummary":
        return cls(
            total_critiques=data.get("total_critiques", 0),
            high_risk=data.get("high_risk", 0),
            medium_risk=data.get("medium_risk", 0),
            low_risk=data.get("low_risk", 0),
            dimensions_covered=data.get("dimensions_covered", []),
        )


@dataclass
class CritiqueResult:
    """完整质疑结果"""
    summary: CritiqueSummary
    critiques: List[CritiqueItem]
    record_text_preview: str = ""
    raw_response: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "summary": self.summary.to_dict(),
            "critiques": [c.to_dict() for c in self.critiques],
            "record_text_preview": self.record_text_preview,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CritiqueResult":
        summary = CritiqueSummary.from_dict(data.get("summary", {}))
        critiques = [CritiqueItem.from_dict(c) for c in data.get("critiques", [])]
        return cls(
            summary=summary,
            critiques=critiques,
            record_text_preview=data.get("record_text_preview", ""),
            raw_response=data,
        )

    def to_json(self) -> str:
        import json
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "CritiqueResult":
        import json
        return cls.from_dict(json.loads(json_str))


# 维度权重配置（诊断依据 > 用药 > 时限 > 病程 > 节点 > 异常处理 > 知情同意 > 检查关联）
DIMENSION_WEIGHTS = {
    CritiqueDimension.DIAGNOSIS_EVIDENCE.value: 1.0,
    CritiqueDimension.MEDICATION_MATCH.value: 0.9,
    CritiqueDimension.TIME_COMPLIANCE.value: 0.7,
    CritiqueDimension.PROGRESS_TIMELINESS.value: 0.6,
    CritiqueDimension.KEY_NODE_COMPLETENESS.value: 0.8,
    CritiqueDimension.ABNORMAL_RESULT_HANDLING.value: 0.85,
    CritiqueDimension.INFORMED_CONSENT.value: 0.75,
    CritiqueDimension.EXAM_CORRELATION.value: 0.65,
}

# 维度中文名称映射
DIMENSION_NAMES = {
    CritiqueDimension.DIAGNOSIS_EVIDENCE.value: "诊断依据充分性",
    CritiqueDimension.MEDICATION_MATCH.value: "用药与诊断匹配",
    CritiqueDimension.TIME_COMPLIANCE.value: "病历时限合规",
    CritiqueDimension.PROGRESS_TIMELINESS.value: "病程记录及时性",
    CritiqueDimension.KEY_NODE_COMPLETENESS.value: "关键节点完整",
    CritiqueDimension.ABNORMAL_RESULT_HANDLING.value: "异常结果处理",
    CritiqueDimension.INFORMED_CONSENT.value: "知情同意完备",
    CritiqueDimension.EXAM_CORRELATION.value: "检查检验关联",
}
