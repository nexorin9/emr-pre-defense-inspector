"""Claude Client - Anthropic Claude 3.5 Sonnet 接口"""
import json
import logging
from typing import Any, Dict, List, Optional

from .base import LLMClient

logger = logging.getLogger(__name__)


class ClaudeClient(LLMClient):
    """Anthropic Claude 系列模型客户端"""

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = None,
        **kwargs
    ):
        super().__init__(model_name=model_name or "claude-sonnet-4-20250514", api_key=api_key, **kwargs)
        self.api_base_url = api_base_url or "https://api.anthropic.com/v1"
        self._client = None

    def _get_client(self):
        """延迟初始化 Claude 客户端"""
        if self._client is None:
            try:
                from anthropic import Anthropic
                self._client = Anthropic(
                    api_key=self.api_key,
                )
            except ImportError:
                logger.warning("anthropic package not installed, using stub client")
                self._client = None
        return self._client

    @property
    def provider_name(self) -> str:
        return "anthropic"

    def health_check(self) -> bool:
        try:
            client = self._get_client()
            if client is None:
                return False
            client.messages.create(
                model=self.model_name,
                max_tokens=10,
                messages=[{"role": "user", "content": "hi"}]
            )
            return True
        except Exception as e:
            logger.error(f"Claude health check failed: {e}")
            return False

    def emit_critique(self, record_text: str, dimensions: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        调用 Claude 生成病历质疑

        Args:
            record_text: 病历文本内容
            dimensions: 关注的质疑维度列表

        Returns:
            结构化质疑结果
        """
        client = self._get_client()
        if client is None:
            return self._stub_response(record_text, dimensions)

        target_dimensions = dimensions or self.supported_dimensions

        system_prompt = self._build_system_prompt(target_dimensions)
        user_prompt = self._build_user_prompt(record_text, target_dimensions)

        try:
            response = client.messages.create(
                model=self.model_name,
                max_tokens=4096,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            result_text = response.content[0].text
            return json.loads(result_text)
        except json.JSONDecodeError as e:
            logger.error(f"Claude response is not valid JSON: {e}")
            return self._stub_response(record_text, dimensions)
        except Exception as e:
            logger.error(f"Claude API call failed: {e}")
            return self._stub_response(record_text, dimensions)

    def _build_system_prompt(self, dimensions: List[str]) -> str:
        """构建系统提示词"""
        dimension_desc = {
            "diagnosis_evidence": "诊断依据充分性：检查诊断依据是否充分、依据与诊断是否匹配",
            "medication_match": "用药与诊断匹配：检查用药是否与诊断相符、有无禁忌用药",
            "time_compliance": "病历时限合规：检查病历是否在规定时间内完成",
            "progress_timeliness": "病程记录及时性：检查病程记录是否及时、间隔是否合规",
            "key_node_completeness": "关键节点完整：检查入院记录、手术记录、出院记录等关键节点是否完整",
            "abnormal_result_handling": "异常结果处理：检查异常检查检验结果是否有关注和处理",
            "informed_consent": "知情同意完备：检查知情同意书是否齐全、内容是否完整",
            "exam_correlation": "检查检验关联：检查检查检验结果与临床决策是否关联",
        }

        dims_text = "\n".join([f"- {d}: {dimension_desc.get(d, d)}" for d in dimensions])

        return f"""你是一位严格公正的上级病历审核医生。你的任务是审查病历文本，识别潜在的问题和风险点。

审核维度：
{dims_text}

输出要求：
1. 以 JSON 格式输出结构化审核结果
2. 每个质疑需包含：维度、风险等级（高/中/低）、原文引用、修改建议
3. 风险等级判断标准：
   - 高风险：可能导致医疗纠纷或安全问题
   - 中风险：需要改进但不至于引发严重后果
   - 低风险：格式或表述问题，不影响医疗质量
4. 保持客观公正，不臆测未记录的事实

输出 JSON 格式：
{{
  "summary": {{
    "total_critiques": number,
    "high_risk": number,
    "medium_risk": number,
    "low_risk": number,
    "dimensions_covered": [dimension names]
  }},
  "critiques": [
    {{
      "dimension": "dimension_name",
      "risk_level": "high|medium|low",
      "quote": "原文引用（50字以内）",
      "location": "在原文中的位置描述",
      "suggestion": "修改建议",
      "confidence": 0.0-1.0
    }}
  ]
}}"""

    def _build_user_prompt(self, record_text: str, dimensions: List[str]) -> str:
        """构建用户提示词"""
        return f"""请审核以下病历文本，关注以下维度：{', '.join(dimensions)}

病历文本：
---
{record_text}
---

请输出 JSON 格式的审核结果。"""

    def _stub_response(self, record_text: str, dimensions: Optional[List[str]]) -> Dict[str, Any]:
        """当 API 不可用时返回的降级响应"""
        logger.warning("Using stub response for Claude client")
        return {
            "summary": {
                "total_critiques": 0,
                "high_risk": 0,
                "medium_risk": 0,
                "low_risk": 0,
                "dimensions_covered": dimensions or [],
                "error": "API unavailable, stub response returned"
            },
            "critiques": [],
            "record_text_preview": record_text[:200] + "..." if len(record_text) > 200 else record_text
        }
