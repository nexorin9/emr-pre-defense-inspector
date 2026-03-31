"""Batch Formatter - 批量处理报告格式化器"""
from typing import Any, Dict, List
from ..models import CritiqueResult, CritiqueSummary, DIMENSION_NAMES


class BatchReport:
    """批量处理汇总报告"""

    def __init__(self):
        self.total_files: int = 0
        self.successful_files: int = 0
        self.failed_files: int = 0
        self.total_critiques: int = 0
        self.total_high_risk: int = 0
        self.total_medium_risk: int = 0
        self.total_low_risk: int = 0
        self.file_results: List[Dict[str, Any]] = []
        self.dimension_counts: Dict[str, int] = {}
        self.department_stats: Dict[str, int] = {}  # 科室分布

    def add_result(self, filename: str, result: CritiqueResult, error: str = None):
        """添加单个文件的结果"""
        self.total_files += 1
        if error:
            self.failed_files += 1
            self.file_results.append({
                "filename": filename,
                "success": False,
                "error": error,
            })
        else:
            self.successful_files += 1
            self.total_critiques += result.summary.total_critiques
            self.total_high_risk += result.summary.high_risk
            self.total_medium_risk += result.summary.medium_risk
            self.total_low_risk += result.summary.low_risk

            # 统计维度分布
            for dim in result.summary.dimensions_covered:
                self.dimension_counts[dim] = self.dimension_counts.get(dim, 0) + 1

            # 提取科室信息（从文件名或内容）
            dept = self._extract_department(filename, result)
            if dept:
                self.department_stats[dept] = self.department_stats.get(dept, 0) + 1

            self.file_results.append({
                "filename": filename,
                "success": True,
                "summary": result.summary.to_dict(),
            })

    def _extract_department(self, filename: str, result: CritiqueResult) -> str:
        """从文件名或结果中提取科室信息"""
        import os
        basename = os.path.basename(filename)
        # 尝试从文件名提取科室
        dept_keywords = ["内科", "外科", "儿科", "妇产科", "急诊", "ICU", "骨科", "神经科", "心血管", "呼吸科"]
        for keyword in dept_keywords:
            if keyword in basename:
                return keyword
        return "其他"

    def get_top_critiques(self, top_n: int = 10) -> List[Dict[str, Any]]:
        """获取高风险质疑 TOP N"""
        all_critiques = []
        for file_result in self.file_results:
            if file_result.get("success") and "summary" in file_result:
                # 这里简化处理，实际需要保存完整的 critiques
                pass
        return all_critiques[:top_n]


class BatchFormatter:
    """批量处理格式化器"""

    @staticmethod
    def format_summary(report: BatchReport) -> str:
        """
        格式化为汇总报告（纯文本）

        Args:
            report: 批量处理汇总报告

        Returns:
            格式化后的汇总报告
        """
        lines = []
        lines.append("=" * 70)
        lines.append("  病历批量预检汇总报告")
        lines.append("=" * 70)
        lines.append("")

        # 总体统计
        lines.append("【总体统计】")
        lines.append(f"  总文件数: {report.total_files}")
        lines.append(f"  成功: {report.successful_files}  失败: {report.failed_files}")
        lines.append(f"  质疑总数: {report.total_critiques}")
        lines.append(f"    🔴 高风险: {report.total_high_risk}")
        lines.append(f"    🟡 中风险: {report.total_medium_risk}")
        lines.append(f"    🟢 低风险: {report.total_low_risk}")
        lines.append("")

        # 科室分布
        if report.department_stats:
            lines.append("【科室分布】")
            for dept, count in sorted(report.department_stats.items(), key=lambda x: -x[1]):
                lines.append(f"  {dept}: {count} 份病历")
            lines.append("")

        # 维度分布
        if report.dimension_counts:
            lines.append("【质疑维度分布】")
            sorted_dims = sorted(report.dimension_counts.items(), key=lambda x: -x[1])
            for dim_id, count in sorted_dims:
                dim_name = DIMENSION_NAMES.get(dim_id, dim_id)
                lines.append(f"  {dim_name}: {count} 处")
            lines.append("")

        # 各文件详情
        lines.append("【文件详情】")
        for file_result in report.file_results:
            if file_result["success"]:
                summary = file_result["summary"]
                status = f"✅ {summary['total_critiques']}质疑(🔴{summary['high_risk']} 🟡{summary['medium_risk']} 🟢{summary['low_risk']})"
            else:
                status = f"❌ {file_result.get('error', '未知错误')}"
            lines.append(f"  {file_result['filename']}: {status}")

        lines.append("")
        lines.append("=" * 70)

        return "\n".join(lines)

    @staticmethod
    def format_json(report: BatchReport, pretty: bool = True) -> str:
        """
        格式化为 JSON

        Args:
            report: 批量处理汇总报告
            pretty: 是否美化输出

        Returns:
            JSON 字符串
        """
        import json

        data = {
            "total_files": report.total_files,
            "successful_files": report.successful_files,
            "failed_files": report.failed_files,
            "total_critiques": report.total_critiques,
            "high_risk": report.total_high_risk,
            "medium_risk": report.total_medium_risk,
            "low_risk": report.total_low_risk,
            "department_stats": report.department_stats,
            "dimension_counts": {k: v for k, v in report.dimension_counts.items()},
            "file_results": report.file_results,
        }

        if pretty:
            return json.dumps(data, ensure_ascii=False, indent=2)
        return json.dumps(data, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def format_markdown(report: BatchReport) -> str:
        """
        格式化为 Markdown

        Args:
            report: 批量处理汇总报告

        Returns:
            Markdown 格式报告
        """
        lines = []
        lines.append("# 病历批量预检汇总报告")
        lines.append("")

        # 总体统计
        lines.append("## 总体统计")
        lines.append("")
        lines.append("| 指标 | 数值 |")
        lines.append("|------|------|")
        lines.append(f"| 总文件数 | {report.total_files} |")
        lines.append(f"| 成功 | {report.successful_files} |")
        lines.append(f"| 失败 | {report.failed_files} |")
        lines.append(f"| 质疑总数 | {report.total_critiques} |")
        lines.append(f"| 🔴 高风险 | {report.total_high_risk} |")
        lines.append(f"| 🟡 中风险 | {report.total_medium_risk} |")
        lines.append(f"| 🟢 低风险 | {report.total_low_risk} |")
        lines.append("")

        # 科室分布
        if report.department_stats:
            lines.append("## 科室分布")
            lines.append("")
            lines.append("| 科室 | 病历数 |")
            lines.append("|------|--------|")
            for dept, count in sorted(report.department_stats.items(), key=lambda x: -x[1]):
                lines.append(f"| {dept} | {count} |")
            lines.append("")

        # 维度分布
        if report.dimension_counts:
            lines.append("## 质疑维度分布")
            lines.append("")
            lines.append("| 维度 | 质疑数 |")
            lines.append("|------|--------|")
            sorted_dims = sorted(report.dimension_counts.items(), key=lambda x: -x[1])
            for dim_id, count in sorted_dims:
                dim_name = DIMENSION_NAMES.get(dim_id, dim_id)
                lines.append(f"| {dim_name} | {count} |")
            lines.append("")

        # 文件详情
        lines.append("## 文件详情")
        lines.append("")
        for file_result in report.file_results:
            if file_result["success"]:
                summary = file_result["summary"]
                badge = f"🔴{summary['high_risk']} 🟡{summary['medium_risk']} 🟢{summary['low_risk']}"
                lines.append(f"- **{file_result['filename']}**: {summary['total_critiques']}质疑 ({badge})")
            else:
                lines.append(f"- **{file_result['filename']}**: ❌ {file_result.get('error', '未知错误')}")

        return "\n".join(lines)