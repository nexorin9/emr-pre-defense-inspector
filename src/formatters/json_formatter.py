"""JSON Formatter - JSON格式输出"""
import json
from typing import Any, Dict

from ..models import CritiqueResult, CritiqueItem, CritiqueSummary


class JSONFormatter:
    """JSON 格式化器"""

    @staticmethod
    def format(result: CritiqueResult, pretty: bool = True) -> str:
        """
        格式化为 JSON 字符串

        Args:
            result: 质疑结果
            pretty: 是否美化输出

        Returns:
            JSON 格式字符串
        """
        data = result.to_dict()
        if pretty:
            return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False)
        return json.dumps(data, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def format_summary(result: CritiqueResult) -> str:
        """
        仅输出摘要统计的 JSON

        Args:
            result: 质疑结果

        Returns:
            摘要 JSON 字符串
        """
        summary = result.summary
        data = {
            "total_critiques": summary.total_critiques,
            "high_risk": summary.high_risk,
            "medium_risk": summary.medium_risk,
            "low_risk": summary.low_risk,
            "dimensions_covered": summary.dimensions_covered,
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    @staticmethod
    def format_compact(result: CritiqueResult) -> str:
        """
        紧凑格式（无缩进）用于日志或调试

        Args:
            result: 质疑结果

        Returns:
            紧凑 JSON 字符串
        """
        return JSONFormatter.format(result, pretty=False)

    @staticmethod
    def to_file(result: CritiqueResult, filepath: str, pretty: bool = True) -> None:
        """
        输出到文件

        Args:
            result: 质疑结果
            filepath: 文件路径
            pretty: 是否美化输出
        """
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(JSONFormatter.format(result, pretty))
