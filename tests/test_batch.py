"""Tests for batch processing functionality"""
import pytest
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from src.formatters.batch_formatter import BatchFormatter, BatchReport
from src.models import CritiqueResult, CritiqueSummary, CritiqueItem


class TestBatchReport:
    """Test BatchReport"""

    def test_empty_report(self):
        """测试空报告"""
        report = BatchReport()
        assert report.total_files == 0
        assert report.successful_files == 0
        assert report.failed_files == 0

    def test_add_successful_result(self):
        """测试添加成功结果"""
        report = BatchReport()

        result = CritiqueResult(
            summary=CritiqueSummary(
                total_critiques=5,
                high_risk=2,
                medium_risk=2,
                low_risk=1,
                dimensions_covered=["diagnosis_evidence", "medication_match"],
            ),
            critiques=[],
        )

        report.add_result("test1.txt", result)
        assert report.total_files == 1
        assert report.successful_files == 1
        assert report.failed_files == 0
        assert report.total_critiques == 5
        assert report.total_high_risk == 2

    def test_add_failed_result(self):
        """测试添加失败结果"""
        report = BatchReport()
        report.add_result("test_fail.txt", None, "文件读取失败")
        assert report.total_files == 1
        assert report.successful_files == 0
        assert report.failed_files == 1


class TestBatchFormatter:
    """Test BatchFormatter"""

    def test_format_summary(self):
        """测试汇总报告格式化"""
        report = BatchReport()
        result = CritiqueResult(
            summary=CritiqueSummary(
                total_critiques=3,
                high_risk=1,
                medium_risk=1,
                low_risk=1,
                dimensions_covered=["diagnosis_evidence"],
            ),
            critiques=[],
        )
        report.add_result("test1.txt", result)

        output = BatchFormatter.format_summary(report)
        assert "病历批量预检汇总报告" in output
        assert "总文件数: 1" in output
        assert "质疑总数: 3" in output

    def test_format_json(self):
        """测试 JSON 格式化"""
        report = BatchReport()
        result = CritiqueResult(
            summary=CritiqueSummary(
                total_critiques=2,
                high_risk=0,
                medium_risk=1,
                low_risk=1,
                dimensions_covered=["time_compliance"],
            ),
            critiques=[],
        )
        report.add_result("test.txt", result)

        json_output = BatchFormatter.format_json(report)
        data = json.loads(json_output)

        assert data["total_files"] == 1
        assert data["successful_files"] == 1
        assert data["total_critiques"] == 2

    def test_format_markdown(self):
        """测试 Markdown 格式化"""
        report = BatchReport()
        result = CritiqueResult(
            summary=CritiqueSummary(
                total_critiques=1,
                high_risk=0,
                medium_risk=1,
                low_risk=0,
                dimensions_covered=["progress_timeliness"],
            ),
            critiques=[],
        )
        report.add_result("internal_medicine.txt", result)

        md_output = BatchFormatter.format_markdown(report)
        assert "# 病历批量预检汇总报告" in md_output
        assert "## 总体统计" in md_output
        assert "internal_medicine.txt" in md_output

    def test_department_extraction(self):
        """测试科室信息提取"""
        report = BatchReport()
        result = CritiqueResult(
            summary=CritiqueSummary(
                total_critiques=1,
                high_risk=0,
                medium_risk=1,
                low_risk=0,
                dimensions_covered=[],
            ),
            critiques=[],
        )

        # 内科文件
        report.add_result("内科病历.txt", result)
        assert "内科" in report.department_stats

        # 外科文件
        report.add_result("外科手术记录.txt", result)
        assert "外科" in report.department_stats


class TestBatchCLI:
    """Test batch CLI integration"""

    def test_batch_command_exists(self):
        """验证 batch 命令存在"""
        from src.cli import cli
        from click.testing import CliRunner

        runner = CliRunner()
        result = runner.invoke(cli, ['batch', '--help'])
        assert result.exit_code == 0
        # 检查中文或英文关键词存在
        assert 'batch' in result.output.lower() or '批量' in result.output

    def test_batch_no_files_found(self):
        """测试批量处理未找到文件"""
        from src.cli import cli
        from click.testing import CliRunner
        import tempfile
        import os

        runner = CliRunner()
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.invoke(cli, ['batch', tmpdir])
            assert "未找到匹配的文件" in result.output

    def test_batch_help_shows_options(self):
        """测试 batch 帮助显示所有选项"""
        from src.cli import cli
        from click.testing import CliRunner

        runner = CliRunner()
        result = runner.invoke(cli, ['batch', '--help'])
        assert '--pattern' in result.output
        assert '--parallel' in result.output
        assert '--output' in result.output
        assert '--engine' in result.output
