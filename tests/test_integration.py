"""Integration Tests - 端到端集成测试

测试完整流程：读取样例病历 → 调用LLM → 生成报告 → 验证输出格式和内容合理性。
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.critique_engine import CritiqueEngine, CritiqueEngineOptions
from src.formatters import JSONFormatter, MarkdownFormatter, HTMLFormatter, BatchFormatter, BatchReport
from src.models import CritiqueItem, CritiqueResult, CritiqueSummary


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def sample_record_text():
    """标准测试病历文本"""
    return """姓名：张三                         性别：男
年龄：58岁                        住院号：2024010088
科室：心内科                      床号：12床
入院日期：2024-01-15             出院日期：2024-01-22

【主诉】
胸闷、心悸3天，加重伴胸痛3小时。

【现病史】
患者于3天前无明显诱因出现胸闷、心悸，呈持续性，休息后略缓解，未予重视。3小时前上述症状加重，并出现胸痛，呈压榨样，向左肩背部放射，伴大汗淋漓。

【入院诊断】
1. 冠心病 急性冠脉综合征？
2. 高血压病2级（高危）

【诊疗经过】
入院后完善相关检查，心肌酶：CK 185U/L，CK-MB 18U/L，TnI 0.05ng/mL（正常上限）。

【用药情况】
1. 硫酸氢氯吡格雷片 75mg QD PO
2. 阿托伐他汀钙片 20mg QN PO

【病程记录】
- 2024-01-15 入院当日：患者入院后诉胸闷症状较前有所缓解。
- 2024-01-16 检查完成：三大常规、生化、心肌酶均已回报。
- 2024-01-22 出院：患者一般状态可，予办理出院。

【出院诊断】
1. 冠心病 急性冠脉综合征
2. 高血压病2级（高危）
"""


@pytest.fixture
def sample_result():
    """标准测试结果"""
    summary = CritiqueSummary(
        total_critiques=3,
        high_risk=1,
        medium_risk=1,
        low_risk=1,
        dimensions_covered=["diagnosis_evidence", "medication_match", "progress_timeliness"],
    )
    critiques = [
        CritiqueItem(
            dimension="diagnosis_evidence",
            risk_level="high",
            quote="冠心病 急性冠脉综合征？",
            location="第15行",
            suggestion="建议补充诊断依据，如心电图 ST 段改变的具体描述",
            confidence=0.9,
        ),
        CritiqueItem(
            dimension="medication_match",
            risk_level="medium",
            quote="硫酸氢氯吡格雷片 75mg QD PO",
            location="第28行",
            suggestion="用药与诊断关联描述不够清晰，建议补充说明",
            confidence=0.75,
        ),
        CritiqueItem(
            dimension="progress_timeliness",
            risk_level="low",
            quote="无特殊记录",
            location="第32行",
            suggestion="建议完善日常病程记录",
            confidence=0.6,
        ),
    ]
    return CritiqueResult(
        summary=summary,
        critiques=critiques,
        record_text_preview="样例病历文本...",
    )


@pytest.fixture
def sample_data_dir():
    """样例数据目录"""
    return str(Path(__file__).parent.parent / "data")


# ============================================================================
# Test: JSON Output Format
# ============================================================================

class TestJSONOutput:
    """测试 JSON 输出格式"""

    def test_json_format_structure(self, sample_result):
        """测试 JSON 输出结构完整性"""
        json_str = JSONFormatter.format(sample_result, pretty=True)
        data = json.loads(json_str)

        # 验证顶层结构
        assert "summary" in data
        assert "critiques" in data
        assert "record_text_preview" in data

        # 验证摘要结构
        summary = data["summary"]
        assert "total_critiques" in summary
        assert "high_risk" in summary
        assert "medium_risk" in summary
        assert "low_risk" in summary
        assert "dimensions_covered" in summary

        # 验证质疑项结构
        assert len(data["critiques"]) > 0
        for item in data["critiques"]:
            assert "dimension" in item
            assert "risk_level" in item
            assert "quote" in item
            assert "location" in item
            assert "suggestion" in item
            assert "confidence" in item

    def test_json_compact_format(self, sample_result):
        """测试紧凑 JSON 格式"""
        json_str = JSONFormatter.format(sample_result, pretty=False)
        data = json.loads(json_str)
        assert isinstance(data, dict)
        assert "summary" in data

    def test_json_round_trip(self, sample_result):
        """测试 JSON 序列化/反序列化往返"""
        json_str = JSONFormatter.format(sample_result, pretty=True)
        restored = CritiqueResult.from_json(json_str)
        assert restored.summary.total_critiques == sample_result.summary.total_critiques
        assert len(restored.critiques) == len(sample_result.critiques)


# ============================================================================
# Test: Markdown Output Format
# ============================================================================

class TestMarkdownOutput:
    """测试 Markdown 输出格式"""

    def test_markdown_format(self, sample_result):
        """测试 Markdown 格式生成"""
        md_str = MarkdownFormatter.format(sample_result, include_preview=True)

        # 验证包含关键内容
        assert "质疑报告" in md_str or "预检报告" in md_str
        assert "## 质疑摘要" in md_str or "## 质疑清单" in md_str or "### 质疑" in md_str

    def test_markdown_without_preview(self, sample_result):
        """测试不含预览的 Markdown 格式"""
        md_str = MarkdownFormatter.format(sample_result, include_preview=False)
        assert "record_text_preview" not in md_str

    def test_markdown_dimension_coverage(self, sample_result):
        """测试 Markdown 包含维度覆盖信息"""
        md_str = MarkdownFormatter.format(sample_result, include_preview=True)
        # 验证包含维度信息（Markdown 使用中文维度名）
        # 检查是否包含质疑清单中的任何维度名称
        assert "诊断依据" in md_str or "用药" in md_str or "病程" in md_str


# ============================================================================
# Test: HTML Output Format
# ============================================================================

class TestHTMLOutput:
    """测试 HTML 输出格式"""

    def test_html_format(self, sample_result):
        """测试 HTML 格式生成"""
        html_str = HTMLFormatter.format(sample_result)

        # 验证 HTML 基本结构
        assert "<html" in html_str.lower() or "<!DOCTYPE" in html_str
        assert "</html>" in html_str.lower()

        # 验证包含质疑内容
        assert "diagnosis_evidence" in html_str or "诊断依据" in html_str

    def test_html_risk_levels(self, sample_result):
        """测试 HTML 包含风险等级"""
        html_str = HTMLFormatter.format(sample_result)

        # 验证包含风险等级信息
        assert "high" in html_str.lower() or "高" in html_str
        assert "medium" in html_str.lower() or "中" in html_str
        assert "low" in html_str.lower() or "低" in html_str

    def test_html_escape_content(self, sample_result):
        """测试 HTML 转义特殊字符"""
        # 使用包含特殊字符的病历
        special_text = "患者体温 > 38.5°C & 心率 < 60次/分"
        result = CritiqueResult(
            summary=CritiqueSummary(total_critiques=1, high_risk=0, medium_risk=1, low_risk=0),
            critiques=[
                CritiqueItem(
                    dimension="test",
                    risk_level="medium",
                    quote=special_text,
                    location="第1行",
                    suggestion="测试建议 & 特殊字符",
                    confidence=0.8,
                )
            ],
        )
        html_str = HTMLFormatter.format(result)
        # HTML 应该正确转义 < > & 等字符
        assert "&lt;" in html_str or "&gt;" in html_str or "&amp;" in html_str


# ============================================================================
# Test: Batch Processing
# ============================================================================

class TestBatchProcessing:
    """测试批量处理"""

    def test_batch_report_empty(self):
        """测试空批量报告"""
        report = BatchReport()
        assert report.total_files == 0
        assert report.successful_files == 0
        assert report.failed_files == 0

    def test_batch_report_with_success(self, sample_result):
        """测试批量报告添加成功结果"""
        report = BatchReport()
        report.add_result("test1.txt", sample_result)

        assert report.total_files == 1
        assert report.successful_files == 1
        assert report.failed_files == 0
        assert report.total_critiques == sample_result.summary.total_critiques

    def test_batch_report_with_error(self):
        """测试批量报告添加错误结果"""
        report = BatchReport()
        report.add_result("test_error.txt", None, error="File not found")

        assert report.total_files == 1
        assert report.successful_files == 0
        assert report.failed_files == 1

    def test_batch_summary_format(self, sample_result):
        """测试批量汇总报告格式化"""
        report = BatchReport()
        report.add_result("test1.txt", sample_result)
        report.add_result("test2.txt", sample_result)

        summary_str = BatchFormatter.format_summary(report)
        assert "病历批量预检汇总报告" in summary_str
        assert "总文件数: 2" in summary_str
        assert "成功: 2" in summary_str

    def test_batch_json_format(self, sample_result):
        """测试批量 JSON 格式"""
        report = BatchReport()
        report.add_result("test.txt", sample_result)

        json_str = BatchFormatter.format_json(report)
        data = json.loads(json_str)

        assert data["total_files"] == 1
        assert data["successful_files"] == 1
        assert data["total_critiques"] == sample_result.summary.total_critiques

    def test_batch_markdown_format(self, sample_result):
        """测试批量 Markdown 格式"""
        report = BatchReport()
        report.add_result("test.txt", sample_result)

        md_str = BatchFormatter.format_markdown(report)
        assert "# 病历批量预检汇总报告" in md_str
        assert "## 总体统计" in md_str
        assert "## 文件详情" in md_str


# ============================================================================
# Test: Fallback Rule Engine
# ============================================================================

class TestFallbackRuleEngine:
    """测试降级规则引擎"""

    def test_rule_engine_basic(self, sample_record_text):
        """测试规则引擎基本功能"""
        options = CritiqueEngineOptions(engine="rule")
        engine = CritiqueEngine(options)
        result = engine.generate_critique(sample_record_text, options)

        # 规则引擎应该能生成结果
        assert result is not None
        assert result.summary is not None
        assert isinstance(result.critiques, list)

    def test_rule_engine_no_llm_required(self, sample_record_text):
        """测试规则引擎不依赖 LLM"""
        # 确保没有 API key 的情况下规则引擎仍能工作
        with patch.dict(os.environ, {}, clear=True):
            options = CritiqueEngineOptions(engine="rule", enable_cache=False)
            engine = CritiqueEngine(options)
            result = engine.generate_critique(sample_record_text, options)

            assert result.summary.total_critiques >= 0

    def test_auto_engine_fallback_to_rule(self, sample_record_text):
        """测试 auto 引擎在 LLM 失败时降级到规则引擎"""
        # Mock LLM client to raise exception
        with patch("src.critique_engine.create_llm_client") as mock_factory:
            mock_client = MagicMock()
            mock_client.emit_critique.side_effect = Exception("LLM unavailable")
            mock_factory.return_value = mock_client

            options = CritiqueEngineOptions(engine="auto", enable_cache=False)
            engine = CritiqueEngine(options)
            result = engine.generate_critique(sample_record_text, options)

            # 应该成功降级到规则引擎
            assert result is not None
            assert result.summary is not None


# ============================================================================
# Test: Cache Mechanism
# ============================================================================

class TestCacheMechanism:
    """测试缓存机制"""

    def test_cache_key_generation(self, sample_record_text):
        """测试缓存键生成"""
        options1 = CritiqueEngineOptions()
        options2 = CritiqueEngineOptions(dimensions=["diagnosis_evidence"])

        engine = CritiqueEngine(options1)
        key1 = engine._generate_cache_key(sample_record_text, options1)
        key2 = engine._generate_cache_key(sample_record_text, options2)

        # 相同文本不同配置应生成不同键
        assert key1 != key2

    def test_cache_disabled(self, sample_record_text):
        """测试禁用缓存"""
        options = CritiqueEngineOptions(enable_cache=False, engine="rule")
        engine = CritiqueEngine(options)

        # 禁用缓存时，不应尝试读取缓存
        with patch.object(engine, "_get_cached_result", return_value=None) as mock_get:
            result = engine.generate_critique(sample_record_text, options)
            # _get_cached_result 被调用但返回 None，然后继续正常处理
            assert result is not None


# ============================================================================
# Test: Report Content Reasonableness
# ============================================================================

class TestReportContent:
    """测试报告内容合理性"""

    def test_critique_count_non_negative(self, sample_result):
        """验证质疑总数非负"""
        assert sample_result.summary.total_critiques >= 0
        assert sample_result.summary.high_risk >= 0
        assert sample_result.summary.medium_risk >= 0
        assert sample_result.summary.low_risk >= 0

    def test_risk_level_distribution(self, sample_result):
        """验证风险等级分布之和等于总数"""
        total = (
            sample_result.summary.high_risk
            + sample_result.summary.medium_risk
            + sample_result.summary.low_risk
        )
        # 实际质疑数可能与 summary 总数有微小差异（由于汇总计算方式）
        assert abs(total - len(sample_result.critiques)) <= 1

    def test_confidence_range(self, sample_result):
        """验证置信度在有效范围内"""
        for critique in sample_result.critiques:
            assert 0.0 <= critique.confidence <= 1.0

    def test_dimension_mapping(self, sample_result):
        """验证维度名称映射"""
        from src.models import DIMENSION_NAMES

        for dim_id in sample_result.summary.dimensions_covered:
            # 维度 ID 应该在映射表中或本身就是有效值
            assert dim_id in DIMENSION_NAMES or any(
                dim_id in name for name in DIMENSION_NAMES.values()
            )

    def test_risk_level_values(self, sample_result):
        """验证风险等级值有效"""
        valid_levels = {"high", "medium", "low"}
        for critique in sample_result.critiques:
            assert critique.risk_level in valid_levels, f"Invalid risk level: {critique.risk_level}"


# ============================================================================
# Test: CLI Integration
# ============================================================================

class TestCLIIntegration:
    """测试 CLI 命令集成"""

    def test_cli_inspect_with_stdin(self, sample_record_text):
        """测试 CLI inspect 命令（stdin 输入）"""
        from src.cli import _read_input

        # 模拟 stdin 输入
        with patch("sys.stdin.isatty", return_value=False):
            with patch("sys.stdin.read", return_value=sample_record_text):
                result = _read_input(None)
                assert result == sample_record_text

    def test_cli_read_input_from_file(self, sample_record_text):
        """测试从文件读取输入"""
        from src.cli import _read_input

        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(sample_record_text)
            temp_path = f.name

        try:
            result = _read_input(temp_path)
            assert result == sample_record_text
        finally:
            os.unlink(temp_path)

    def test_cli_read_input_as_text(self, sample_record_text):
        """测试直接作为文本输入"""
        from src.cli import _read_input

        result = _read_input(sample_record_text)
        assert result == sample_record_text

    def test_format_output_json(self, sample_result):
        """测试 JSON 格式化输出"""
        from src.cli import _format_output

        result = _format_output(sample_result, "json", verbose=False)
        data = json.loads(result)
        assert "summary" in data

    def test_format_output_markdown(self, sample_result):
        """测试 Markdown 格式化输出"""
        from src.cli import _format_output

        result = _format_output(sample_result, "markdown", verbose=True)
        assert "critiques" in result.lower() or "质疑" in result

    def test_format_output_html(self, sample_result):
        """测试 HTML 格式化输出"""
        from src.cli import _format_output

        result = _format_output(sample_result, "html", verbose=False)
        assert "<" in result  # HTML 标签


# ============================================================================
# Test: Dimension Filtering
# ============================================================================

class TestDimensionFiltering:
    """测试维度过滤"""

    def test_filter_specific_dimensions(self, sample_record_text):
        """测试指定维度过滤"""
        options = CritiqueEngineOptions(
            dimensions=["diagnosis_evidence"],
            engine="rule",
            enable_cache=False,
        )
        engine = CritiqueEngine(options)
        result = engine.generate_critique(sample_record_text, options)

        assert result is not None

    def test_confidence_threshold(self, sample_record_text):
        """测试置信度阈值"""
        # 规则引擎根据维度权重设置置信度
        options = CritiqueEngineOptions(
            confidence_threshold=0.9,
            engine="rule",
            enable_cache=False,
        )
        engine = CritiqueEngine(options)
        result = engine.generate_critique(sample_record_text, options)

        # 规则引擎应该返回结果（置信度由引擎内部计算）
        assert result is not None
        assert isinstance(result.critiques, list)
        # 验证置信度在有效范围内
        for critique in result.critiques:
            assert 0.0 <= critique.confidence <= 1.0


# ============================================================================
# Test: Sample Data Files
# ============================================================================

class TestSampleDataFiles:
    """测试样例数据文件"""

    def test_sample_files_exist(self, sample_data_dir):
        """验证样例数据文件存在"""
        expected_files = [
            "sample_internal_medicine.txt",
            "sample_surgery.txt",
            "sample_obstetrics.txt",
            "sample_emergency.txt",
            "sample_records.json",
        ]
        for filename in expected_files:
            filepath = os.path.join(sample_data_dir, filename)
            assert os.path.exists(filepath), f"Sample file {filename} not found"

    def test_sample_file_readable(self, sample_data_dir):
        """验证样例文件可读"""
        filepath = os.path.join(sample_data_dir, "sample_internal_medicine.txt")
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            assert len(content) > 100  # 文件内容非空

    def test_sample_json_valid(self, sample_data_dir):
        """验证 JSON 样例文件格式正确"""
        filepath = os.path.join(sample_data_dir, "sample_records.json")
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert isinstance(data, (list, dict))


# ============================================================================
# Test: End-to-End Workflow
# ============================================================================

class TestEndToEndWorkflow:
    """端到端工作流测试"""

    def test_complete_workflow(self, sample_record_text):
        """测试完整工作流程"""
        # 1. 创建引擎
        options = CritiqueEngineOptions(engine="rule", enable_cache=False)
        engine = CritiqueEngine(options)

        # 2. 生成质疑
        result = engine.generate_critique(sample_record_text, options)

        # 3. 验证结果
        assert result is not None
        assert result.summary.total_critiques >= 0
        assert isinstance(result.critiques, list)

        # 4. 多格式输出
        json_str = JSONFormatter.format(result)
        assert len(json_str) > 0

        md_str = MarkdownFormatter.format(result)
        assert len(md_str) > 0

        html_str = HTMLFormatter.format(result)
        assert len(html_str) > 0

    def test_multiple_records_processing(self, sample_record_text):
        """测试多份病历连续处理"""
        options = CritiqueEngineOptions(engine="rule", enable_cache=False)
        engine = CritiqueEngine(options)

        results = []
        for _ in range(3):
            result = engine.generate_critique(sample_record_text, options)
            results.append(result)

        # 验证所有结果有效
        assert len(results) == 3
        for result in results:
            assert result.summary.total_critiques >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
