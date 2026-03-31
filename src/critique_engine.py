"""Critique Engine - 多维度质疑生成引擎

核心模块：接收病历文本，调用LLM，按多维度生成质疑清单。
实现降级策略：当LLM不可用时使用规则引擎+关键词匹配生成降级报告。
"""

import json
import logging
import re
import hashlib
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from .models import (
    CritiqueItem,
    CritiqueResult,
    CritiqueSummary,
    RiskLevel,
)
from .prompts.senior_physician_prompt import (
    build_critique_request_prompt,
    validate_output_schema,
    DIMENSION_DESCRIPTIONS,
    DIMENSION_WEIGHTS,
)
from .llm_factory import create_llm_client, detect_available_provider

logger = logging.getLogger(__name__)


@dataclass
class CritiqueEngineOptions:
    """质疑引擎配置选项"""
    dimensions: Optional[List[str]] = None  # 指定维度，None表示全部
    confidence_threshold: float = 0.5       # 置信度阈值
    engine: str = "auto"                      # "llm", "rule", "auto"
    model_name: Optional[str] = None          # 指定模型
    api_key: Optional[str] = None             # 指定API Key
    api_base_url: Optional[str] = None        # API Base URL
    enable_cache: bool = True                # 是否启用缓存


class CritiqueEngine:
    """多维度质疑生成引擎"""

    def __init__(self, options: Optional[CritiqueEngineOptions] = None):
        self.options = options or CritiqueEngineOptions()
        self._llm_client = None

    @property
    def llm_client(self):
        """延迟创建 LLM 客户端"""
        if self._llm_client is None:
            self._llm_client = create_llm_client(
                model_name=self.options.model_name,
                api_key=self.options.api_key,
                api_base_url=self.options.api_base_url,
            )
        return self._llm_client

    def generate_critique(
        self,
        record_text: str,
        options: Optional[CritiqueEngineOptions] = None,
    ) -> CritiqueResult:
        """
        生成病历质疑报告

        Args:
            record_text: 病历文本内容
            options: 配置选项，None则使用默认配置

        Returns:
            CritiqueResult: 结构化质疑结果
        """
        opts = options or self.options

        # 文本预处理
        cleaned_text = self._preprocess_text(record_text)

        # 缓存查询（如果启用）
        if opts.enable_cache:
            cached = self._get_cached_result(cleaned_text, opts)
            if cached:
                logger.info("使用缓存的质疑结果")
                return cached

        # 根据引擎选择策略
        if opts.engine == "rule":
            result = self._fallback_rule_critique(cleaned_text, opts)
        elif opts.engine == "llm":
            result = self._call_llm_critique(cleaned_text, opts)
        else:  # auto
            try:
                result = self._call_llm_critique(cleaned_text, opts)
            except Exception as e:
                logger.warning(f"LLM 调用失败，使用降级规则引擎: {e}")
                result = self._fallback_rule_critique(cleaned_text, opts)

        # 缓存结果
        if opts.enable_cache:
            self._set_cached_result(cleaned_text, result, opts)

        return result

    def _preprocess_text(self, text: str) -> str:
        """文本预处理"""
        # 移除多余空白
        lines = text.split("\n")
        cleaned_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped:
                cleaned_lines.append(stripped)
        return "\n".join(cleaned_lines)

    def _call_llm_critique(
        self,
        record_text: str,
        options: CritiqueEngineOptions,
    ) -> CritiqueResult:
        """
        调用 LLM 生成结构化质疑

        Args:
            record_text: 预处理后的病历文本
            options: 配置选项

        Returns:
            CritiqueResult
        """
        # 构建 prompt
        prompt = build_critique_request_prompt(
            record_text=record_text,
            dimensions=options.dimensions,
            confidence_threshold=options.confidence_threshold,
        )

        # 调用 LLM
        raw_response = self.llm_client.emit_critique(
            record_text=record_text,
            dimensions=options.dimensions,
        )

        # 解析响应
        try:
            if isinstance(raw_response, str):
                # 尝试从字符串中提取 JSON
                data = self._extract_json(raw_response)
            elif isinstance(raw_response, dict):
                data = raw_response
            else:
                raise ValueError(f"Unexpected response type: {type(raw_response)}")

            # 验证 schema
            if not validate_output_schema(data):
                logger.warning("LLM 响应不符合预期 Schema，使用降级策略")
                return self._fallback_rule_critique(record_text, options)

            # 构建结果
            return self._build_critique_result(data, record_text)

        except Exception as e:
            logger.error(f"解析 LLM 响应失败: {e}")
            raise

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """从文本中提取 JSON"""
        # 尝试直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 尝试提取 ```json ... ``` 块
        json_pattern = r"```json\s*([\s\S]*?)\s*```"
        matches = re.findall(json_pattern, text)
        for match in matches:
            try:
                return json.loads(match)
            except json.JSONDecodeError:
                continue

        # 尝试提取 { ... } 结构
        brace_pattern = r"\{[\s\S]*\}"
        matches = re.findall(brace_pattern, text)
        for match in matches:
            try:
                return json.loads(match)
            except json.JSONDecodeError:
                continue

        raise ValueError("无法从响应中提取 JSON")

    def _build_critique_result(
        self,
        data: Dict[str, Any],
        record_text: str,
    ) -> CritiqueResult:
        """从 LLM 数据构建 CritiqueResult"""
        summary_data = data.get("summary", {})
        critiques_data = data.get("critiques", [])

        # 构建质疑项
        critiques = []
        for c_data in critiques_data:
            # 段落定位
            location = c_data.get("location", "")
            quote = c_data.get("quote", "")

            # 如果没有 location，尝试从原文中定位
            if not location and quote:
                location = self._find_location(record_text, quote)

            critique = CritiqueItem(
                dimension=c_data.get("dimension", ""),
                risk_level=c_data.get("risk_level", "medium"),
                quote=quote,
                location=location,
                suggestion=c_data.get("suggestion", ""),
                confidence=c_data.get("confidence", 0.5),
            )
            critiques.append(critique)

        # 构建摘要
        summary = CritiqueSummary(
            total_critiques=summary_data.get("total_critiques", len(critiques)),
            high_risk=summary_data.get("high_risk", 0),
            medium_risk=summary_data.get("medium_risk", 0),
            low_risk=summary_data.get("low_risk", 0),
            dimensions_covered=summary_data.get("dimensions_covered", []),
        )

        return CritiqueResult(
            summary=summary,
            critiques=critiques,
            record_text_preview=record_text[:200] + "..." if len(record_text) > 200 else record_text,
            raw_response=data,
        )

    def _find_location(self, text: str, quote: str, max_context: int = 50) -> str:
        """在原文中定位引用段落的位置"""
        if not quote or not text:
            return "未知位置"

        # 查找引用的位置
        idx = text.find(quote)
        if idx == -1:
            # 尝试更宽松的匹配
            quote_words = quote.split()[:3]
            for word in quote_words:
                if word in text:
                    idx = text.find(word)
                    break
            else:
                return "未知位置"

        # 计算行号
        lines_before = text[:idx].count("\n")
        line_start = idx
        line_end = idx + len(quote)

        # 获取所在行
        text_lines = text.split("\n")
        if lines_before < len(text_lines):
            line_content = text_lines[lines_before]
            if len(line_content) > max_context:
                line_content = line_content[:max_context] + "..."
            return f"第{lines_before + 1}行: {line_content}"

        return f"第{lines_before + 1}行"

    def _fallback_rule_critique(
        self,
        record_text: str,
        options: CritiqueEngineOptions,
    ) -> CritiqueResult:
        """
        降级规则引擎：基于关键词匹配生成质疑

        Args:
            record_text: 预处理后的病历文本
            options: 配置选项

        Returns:
            CritiqueResult
        """
        critiques = []

        # 根据配置的维度或全部维度进行检查
        dimensions_to_check = options.dimensions or list(DIMENSION_DESCRIPTIONS.keys())

        for dim_id in dimensions_to_check:
            dim_config = DIMENSION_DESCRIPTIONS.get(dim_id, {})
            dim_name = dim_config.get("name", dim_id)
            keywords = dim_config.get("keywords", [])

            # 关键词缺失检测
            missing_keywords = self._detect_missing_keywords(
                record_text, keywords, dim_id
            )
            for missing in missing_keywords:
                critiques.append(missing)

        # 计算摘要
        high_count = sum(1 for c in critiques if c.risk_level == RiskLevel.HIGH.value)
        medium_count = sum(1 for c in critiques if c.risk_level == RiskLevel.MEDIUM.value)
        low_count = sum(1 for c in critiques if c.risk_level == RiskLevel.LOW.value)

        summary = CritiqueSummary(
            total_critiques=len(critiques),
            high_risk=high_count,
            medium_risk=medium_count,
            low_risk=low_count,
            dimensions_covered=list(set(c.dimension for c in critiques)),
        )

        return CritiqueResult(
            summary=summary,
            critiques=critiques,
            record_text_preview=record_text[:200] + "..." if len(record_text) > 200 else record_text,
        )

    def _detect_missing_keywords(
        self,
        text: str,
        keywords: List[str],
        dimension: str,
    ) -> List[CritiqueItem]:
        """检测关键词缺失"""
        critiques = []
        text_lower = text.lower()

        # 为每个关键词检测缺失
        for keyword in keywords:
            keyword_lower = keyword.lower()
            if keyword_lower not in text_lower:
                # 找到最接近的上下文
                quote, location = self._find_nearest_context(text, keyword)

                # 根据维度确定风险等级
                risk_level = self._calculate_risk_level(dimension, keyword)

                # 置信度基于关键词重要性
                confidence = DIMENSION_WEIGHTS.get(dimension, 0.5)

                critique = CritiqueItem(
                    dimension=dimension,
                    risk_level=risk_level,
                    quote=quote or f"缺少「{keyword}」相关内容",
                    location=location,
                    suggestion=self._generate_suggestion(dimension, keyword, text),
                    confidence=confidence,
                )
                critiques.append(critique)

        return critiques

    def _find_nearest_context(
        self,
        text: str,
        keyword: str,
        context_chars: int = 50,
    ) -> tuple:
        """找到关键词最近的上下文"""
        keywords_to_try = [
            keyword,
            keyword.replace("检查", "检验"),
            keyword.replace("检验", "检查"),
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
                lines = text[:idx].count("\n")
                return context, f"第{lines + 1}行附近"

        return "", "未找到相关段落"

    def _calculate_risk_level(self, dimension: str, keyword: str) -> str:
        """计算风险等级"""
        # 高风险关键词
        high_risk_patterns = [
            "手术", "知情同意", "麻醉", "输血", "有创",
            "诊断", "依据", "鉴别诊断",
        ]

        # 中风险关键词
        medium_risk_patterns = [
            "病程", "记录", "查房", "会诊",
            "异常", "危急值", "处理",
        ]

        for pattern in high_risk_patterns:
            if pattern in keyword:
                return RiskLevel.HIGH.value

        for pattern in medium_risk_patterns:
            if pattern in keyword:
                return RiskLevel.MEDIUM.value

        return RiskLevel.LOW.value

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

    def _get_cached_result(
        self,
        text: str,
        options: CritiqueEngineOptions,
    ) -> Optional[CritiqueResult]:
        """从缓存获取结果"""
        cache_key = self._generate_cache_key(text, options)
        cache_path = self._get_cache_path(cache_key)

        try:
            import os
            if os.path.exists(cache_path):
                import time
                # 检查是否过期（24小时）
                if time.time() - os.path.getmtime(cache_path) < 86400:
                    with open(cache_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    return CritiqueResult.from_dict(data)
        except Exception as e:
            logger.warning(f"读取缓存失败: {e}")

        return None

    def _set_cached_result(
        self,
        text: str,
        result: CritiqueResult,
        options: CritiqueEngineOptions,
    ) -> None:
        """设置缓存"""
        cache_key = self._generate_cache_key(text, options)
        cache_path = self._get_cache_path(cache_key)

        try:
            import os
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"写入缓存失败: {e}")

    def _generate_cache_key(self, text: str, options: CritiqueEngineOptions) -> str:
        """生成缓存键"""
        key_parts = [
            text,
            ",".join(sorted(options.dimensions or [])),
            str(options.confidence_threshold),
            options.engine,
            options.model_name or "",
        ]
        key_str = "|".join(key_parts)
        return hashlib.sha256(key_str.encode()).hexdigest()

    def _get_cache_path(self, cache_key: str) -> str:
        """获取缓存路径"""
        import os
        cache_dir = os.path.expanduser("~/.cache/emr-pre-defense/")
        return os.path.join(cache_dir, f"{cache_key}.json")


def generate_critique(
    record_text: str,
    options: Optional[CritiqueEngineOptions] = None,
) -> CritiqueResult:
    """
    便捷函数：生成病历质疑报告

    Args:
        record_text: 病历文本内容
        options: 配置选项

    Returns:
        CritiqueResult
    """
    engine = CritiqueEngine(options)
    return engine.generate_critique(record_text, options)
