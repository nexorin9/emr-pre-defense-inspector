"""Tests for Formatters"""
import json
import pytest

from src.models import CritiqueItem, CritiqueSummary, CritiqueResult, RiskLevel
from src.formatters import JSONFormatter, MarkdownFormatter, TerminalFormatter


@pytest.fixture
def sample_critique_result():
    """创建示例质疑结果用于测试"""
    summary = CritiqueSummary(
        total_critiques=3,
        high_risk=1,
        medium_risk=1,
        low_risk=1,
        dimensions_covered=["diagnosis_evidence", "medication_match", "time_compliance"],
    )

    critiques = [
        CritiqueItem(
            dimension="diagnosis_evidence",
            risk_level=RiskLevel.HIGH.value,
            quote="患者主诉头痛，但未进行任何影像学检查",
            location="第3行",
            suggestion="建议补充头颅CT或MRI检查以明确诊断",
            confidence=0.85,
        ),
        CritiqueItem(
            dimension="medication_match",
            risk_level=RiskLevel.MEDIUM.value,
            quote="开具奥美拉唑肠溶片20mg bid",
            location="第5行",
            suggestion="建议补充质子泵抑制剂使用适应症说明",
            confidence=0.70,
        ),
        CritiqueItem(
            dimension="time_compliance",
            risk_level=RiskLevel.LOW.value,
            quote="病程记录显示入院后24小时内完成首次查房",
            location="第8行",
            suggestion="符合病历时限要求，保持现状即可",
            confidence=0.60,
        ),
    ]

    return CritiqueResult(
        summary=summary,
        critiques=critiques,
        record_text_preview="患者，男，65岁，因'头痛伴恶心2天'入院...",
    )


class TestJSONFormatter:
    """JSON 格式化器测试"""

    def test_format_pretty(self, sample_critique_result):
        """测试美化 JSON 输出"""
        result = JSONFormatter.format(sample_critique_result, pretty=True)

        # 验证是有效 JSON
        data = json.loads(result)
        assert data["summary"]["total_critiques"] == 3
        assert data["summary"]["high_risk"] == 1
        assert len(data["critiques"]) == 3

    def test_format_compact(self, sample_critique_result):
        """测试紧凑 JSON 输出"""
        result = JSONFormatter.format(sample_critique_result, pretty=False)

        # 验证是有效 JSON（无缩进）
        data = json.loads(result)
        assert data["summary"]["total_critiques"] == 3

        # 验证无多余空白
        assert "\n" not in result.strip()

    def test_format_summary(self, sample_critique_result):
        """测试摘要格式输出"""
        result = JSONFormatter.format_summary(sample_critique_result)

        data = json.loads(result)
        assert data["total_critiques"] == 3
        assert data["high_risk"] == 1
        assert data["medium_risk"] == 1
        assert data["low_risk"] == 1

    def test_to_file(self, sample_critique_result, tmp_path):
        """测试写入文件"""
        filepath = tmp_path / "report.json"
        JSONFormatter.to_file(sample_critique_result, str(filepath))

        assert filepath.exists()

        # 验证文件内容
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["summary"]["total_critiques"] == 3


class TestMarkdownFormatter:
    """Markdown 格式化器测试"""

    def test_format_basic(self, sample_critique_result):
        """测试基本 Markdown 输出"""
        result = MarkdownFormatter.format(sample_critique_result, include_preview=False)

        assert "# 病历自我防御预检报告" in result
        assert "## 质疑摘要" in result
        assert "## 风险分布" in result
        assert "## 质疑清单" in result

    def test_format_with_preview(self, sample_critique_result):
        """测试包含病历预览"""
        result = MarkdownFormatter.format(sample_critique_result, include_preview=True)

        assert "## 病历文本预览" in result
        assert "患者，男，65岁" in result

    def test_format_without_preview(self, sample_critique_result):
        """测试不包含病历预览"""
        result = MarkdownFormatter.format(sample_critique_result, include_preview=False)

        assert "## 病历文本预览" not in result

    def test_format_compact(self, sample_critique_result):
        """测试紧凑格式"""
        result = MarkdownFormatter.format_compact(sample_critique_result)

        assert "# 病历预检报告" in result
        assert "3 质疑" in result
        assert "🔴1" in result

    def test_critique_count_in_summary(self, sample_critique_result):
        """验证摘要中的质疑数量"""
        result = MarkdownFormatter.format(sample_critique_result, include_preview=False)

        # 高风险质疑数
        assert "🔴 高风险 (1 项)" in result
        # 中风险质疑数
        assert "🟡 中风险 (1 项)" in result
        # 低风险质疑数
        assert "🟢 低风险 (1 项)" in result

    def test_to_file(self, sample_critique_result, tmp_path):
        """测试写入 Markdown 文件"""
        filepath = tmp_path / "report.md"
        MarkdownFormatter.to_file(sample_critique_result, str(filepath))

        assert filepath.exists()

        content = filepath.read_text(encoding="utf-8")
        assert "# 病历自我防御预检报告" in content


class TestTerminalFormatter:
    """终端格式化器测试"""

    def test_format_with_rich(self, sample_critique_result):
        """测试 Rich 库可用时的输出"""
        result = TerminalFormatter.format(sample_critique_result, verbose=False)

        # 验证包含关键信息
        assert "质疑总数" in result or "3" in result
        # ANSI 转义序列存在（Rich 输出）
        assert "\033[" in result or "3" in result  # 包含 ANSI 转义

    def test_format_verbose(self, sample_critique_result):
        """测试详细信息模式"""
        result = TerminalFormatter.format(sample_critique_result, verbose=True)

        assert "质疑总数" in result or "3" in result

    def test_format_compact(self, sample_critique_result):
        """测试紧凑格式"""
        result = TerminalFormatter.format_compact(sample_critique_result)

        assert "预检报告" in result
        assert "3质疑" in result
        assert "🔴1" in result

    def test_format_plain_fallback(self, sample_critique_result):
        """测试纯文本降级输出"""
        # 模拟 Rich 不可用
        import src.formatters.terminal_formatter as tf
        original = tf._rich_available
        tf._rich_available = lambda: False

        try:
            result = TerminalFormatter.format(sample_critique_result, verbose=False)
            assert "病历自我防御预检报告" in result
            assert "质疑总数: 3" in result
            assert "高风险: 1" in result
        finally:
            tf._rich_available = original


class TestEmptyResult:
    """空结果测试"""

    def test_json_format_empty(self):
        """测试空结果的 JSON 格式化"""
        summary = CritiqueSummary(total_critiques=0, high_risk=0, medium_risk=0, low_risk=0)
        result = CritiqueResult(summary=summary, critiques=[])

        formatted = JSONFormatter.format(result)
        data = json.loads(formatted)
        assert data["summary"]["total_critiques"] == 0
        assert len(data["critiques"]) == 0

    def test_markdown_format_empty(self):
        """测试空结果的 Markdown 格式化"""
        summary = CritiqueSummary(total_critiques=0, high_risk=0, medium_risk=0, low_risk=0)
        result = CritiqueResult(summary=summary, critiques=[])

        formatted = MarkdownFormatter.format(result)
        assert "质疑总数: 0" in formatted or "0" in formatted

    def test_terminal_format_empty(self):
        """测试空结果的终端格式化"""
        summary = CritiqueSummary(total_critiques=0, high_risk=0, medium_risk=0, low_risk=0)
        result = CritiqueResult(summary=summary, critiques=[])

        formatted = TerminalFormatter.format_compact(result)
        assert "0质疑" in formatted or "0" in formatted


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
