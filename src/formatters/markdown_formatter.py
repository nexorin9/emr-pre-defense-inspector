"""Markdown Formatter - Markdown格式输出"""
from typing import Dict, List

from ..models import CritiqueResult, CritiqueItem, CritiqueSummary, RiskLevel, DIMENSION_NAMES


class MarkdownFormatter:
    """Markdown 格式化器"""

    @staticmethod
    def format(result: CritiqueResult, include_preview: bool = True) -> str:
        """
        格式化为 Markdown 报告

        Args:
            result: 质疑结果
            include_preview: 是否包含病历预览

        Returns:
            Markdown 格式字符串
        """
        lines = []

        # 标题
        lines.append("# 病历自我防御预检报告\n")

        # 摘要统计
        lines.append(MarkdownFormatter._format_summary(result.summary))

        # 风险分布
        lines.append(MarkdownFormatter._format_risk_distribution(result.summary))

        # 各维度质疑清单
        if result.critiques:
            lines.append(MarkdownFormatter._format_critiques(result.critiques))

        # 病历预览
        if include_preview and result.record_text_preview:
            lines.append("\n## 病历文本预览\n")
            lines.append(f"```\n{result.record_text_preview}\n```\n")

        return "\n".join(lines)

    @staticmethod
    def _format_summary(summary: CritiqueSummary) -> str:
        """格式化摘要"""
        lines = [
            "## 质疑摘要\n",
            "| 指标 | 数值 |",
            "|------|------|",
            f"| 质疑总数 | **{summary.total_critiques}** |",
            f"| 🔴 高风险 | {summary.high_risk} |",
            f"| 🟡 中风险 | {summary.medium_risk} |",
            f"| 🟢 低风险 | {summary.low_risk} |",
            f"| 涉及维度 | {len(summary.dimensions_covered)} |",
            "",
        ]

        if summary.dimensions_covered:
            dim_names = [DIMENSION_NAMES.get(d, d) for d in summary.dimensions_covered]
            lines.append(f"**覆盖维度**：{', '.join(dim_names)}\n")

        return "\n".join(lines)

    @staticmethod
    def _format_risk_distribution(summary: CritiqueSummary) -> str:
        """格式化风险分布"""
        total = summary.total_critiques
        if total == 0:
            return "## 风险分布\n\n无质疑项，分布均匀。\n"

        high_pct = summary.high_risk / total * 100
        medium_pct = summary.medium_risk / total * 100
        low_pct = summary.low_risk / total * 100

        # ASCII 条形图
        bar_max = 30
        high_bar = int(high_pct / 100 * bar_max)
        medium_bar = int(medium_pct / 100 * bar_max)
        low_bar = int(low_pct / 100 * bar_max)

        lines = [
            "## 风险分布\n",
            "```",
            f"高风险   [{'#' * high_bar}{' ' * (bar_max - high_bar)}] {high_pct:.1f}% ({summary.high_risk})",
            f"中风险   [{'#' * medium_bar}{' ' * (bar_max - medium_bar)}] {medium_pct:.1f}% ({summary.medium_risk})",
            f"低风险   [{'#' * low_bar}{' ' * (bar_max - low_bar)}] {low_pct:.1f}% ({summary.low_risk})",
            "```\n",
        ]

        return "\n".join(lines)

    @staticmethod
    def _format_critiques(critiques: List[CritiqueItem]) -> str:
        """格式化质疑清单"""
        lines = ["## 质疑清单\n"]

        # 按风险等级分组
        by_risk = {"high": [], "medium": [], "low": []}
        for c in critiques:
            by_risk.get(c.risk_level, by_risk["low"]).append(c)

        # 高风险在前
        for risk_level in ["high", "medium", "low"]:
            items = by_risk[risk_level]
            if not items:
                continue

            risk_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(risk_level, "⚪")
            risk_name = {"high": "高风险", "medium": "中风险", "low": "低风险"}.get(risk_level, "未知")

            lines.append(f"### {risk_emoji} {risk_name} ({len(items)} 项)\n")

            for i, item in enumerate(items, 1):
                dim_name = DIMENSION_NAMES.get(item.dimension, item.dimension)
                lines.append(f"#### {i}. {dim_name}\n")
                lines.append(f"- **风险等级**：{risk_name}")
                lines.append(f"- **位置**：{item.location}")
                lines.append(f"- **涉及内容**：> {item.quote}")
                lines.append(f"- **修改建议**：{item.suggestion}")
                lines.append(f"- **置信度**：{item.confidence:.0%}\n")

        return "\n".join(lines)

    @staticmethod
    def format_compact(result: CritiqueResult) -> str:
        """
        紧凑格式（一行式）用于日志

        Args:
            result: 质疑结果

        Returns:
            紧凑 Markdown 字符串
        """
        summary = result.summary
        lines = [
            f"# 病历预检报告: {summary.total_critiques} 质疑",
            f"[🔴{summary.high_risk} 🟡{summary.medium_risk} 🟢{summary.low_risk}]",
        ]

        for c in result.critiques[:5]:  # 最多5条
            dim_name = DIMENSION_NAMES.get(c.dimension, c.dimension)[:8]
            lines.append(f"- [{c.risk_level[0].upper()}] {dim_name}: {c.suggestion[:40]}...")

        if len(result.critiques) > 5:
            lines.append(f"... 还有 {len(result.critiques) - 5} 条质疑")

        return "\n".join(lines)

    @staticmethod
    def to_file(result: CritiqueResult, filepath: str) -> None:
        """
        输出到 Markdown 文件

        Args:
            result: 质疑结果
            filepath: 文件路径
        """
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(MarkdownFormatter.format(result))
