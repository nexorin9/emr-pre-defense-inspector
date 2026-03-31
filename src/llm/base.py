"""LLM Client Base - LLM 客户端抽象基类"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class LLMClient(ABC):
    """LLM 客户端抽象基类"""

    def __init__(self, model_name: Optional[str] = None, api_key: Optional[str] = None, **kwargs):
        self.model_name = model_name
        self.api_key = api_key
        self.extra_params = kwargs

    @abstractmethod
    def emit_critique(self, record_text: str, dimensions: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        生成病历质疑

        Args:
            record_text: 病历文本内容
            dimensions: 关注的质疑维度列表，None 表示全部维度

        Returns:
            包含质疑结果的字典，符合 CritiqueResult JSON Schema
        """
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """检查 LLM 服务是否可用"""
        pass

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """返回 LLM 提供者名称"""
        pass

    @property
    def supported_dimensions(self) -> List[str]:
        """支持的质疑维度列表"""
        return [
            "diagnosis_evidence",      # 诊断依据充分性
            "medication_match",        # 用药与诊断匹配
            "time_compliance",         # 病历时限合规
            "progress_timeliness",     # 病程记录及时性
            "key_node_completeness",   # 关键节点完整
            "abnormal_result_handling",# 异常结果处理
            "informed_consent",        # 知情同意完备
            "exam_correlation",        # 检查检验关联
        ]
