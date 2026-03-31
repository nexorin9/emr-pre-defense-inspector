"""Test HTML Formatter - 测试 HTML 格式化器"""
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.formatters import HTMLFormatter
from src.models import CritiqueResult, CritiqueSummary, CritiqueItem


def test_html_formatter_with_data():
    """测试有质疑数据的 HTML 生成"""
    # 构建测试数据
    summary = CritiqueSummary(
        total_critiques=5,
        high_risk=2,
        medium_risk=2,
        low_risk=1,
        dimensions_covered=["diagnosis_evidence", "medication_match", "time_compliance"],
    )

    critiques = [
        CritiqueItem(
            dimension="diagnosis_evidence",
            risk_level="high",
            quote="患者主诉「头痛2天」，但入院诊断为「急性胃炎」",
            location="首次病程记录 第3行",
            suggestion="请补充头痛与胃炎的关联性分析，或更正诊断",
            confidence=0.9,
        ),
        CritiqueItem(
            dimension="medication_match",
            risk_level="high",
            quote="开具「氨溴索注射液」但病历中无呼吸道诊断",
            location="临时医嘱 第5行",
            suggestion="核对用药与诊断是否匹配，如有误请更正",
            confidence=0.85,
        ),
        CritiqueItem(
            dimension="time_compliance",
            risk_level="medium",
            quote="手术记录未在术后24小时内完成",
            location="手术记录",
            suggestion="请尽快完成手术记录并如实填写时间",
            confidence=0.75,
        ),
        CritiqueItem(
            dimension="informed_consent",
            risk_level="medium",
            quote="知情同意书缺少患者签署日期",
            location="知情同意书",
            suggestion="请补充患者签署日期",
            confidence=0.8,
        ),
        CritiqueItem(
            dimension="progress_timeliness",
            risk_level="low",
            quote="病程记录时间间隔稍长，建议更密集记录",
            location="病程记录",
            suggestion="建议每日记录病程，特殊情况增加记录频次",
            confidence=0.6,
        ),
    ]

    result = CritiqueResult(
        summary=summary,
        critiques=critiques,
        record_text_preview="患者姓名：张三\n入院时间：2024-01-15\n主诉：头痛2天\n...",
    )

    # 生成 HTML
    html = HTMLFormatter.format(result)

    # 验证基本结构
    assert "<!DOCTYPE html>" in html
    assert "病历自我防御预检报告" in html
    assert "5" in html  # 总质疑数
    assert "2" in html  # 高风险数
    assert "diagnosis_evidence" in html or "诊断依据充分性" in html
    assert "折叠" in html or "critique-card" in html

    print("✓ HTML 格式化器测试通过")
    print(f"  - 生成 HTML 长度: {len(html)} 字符")
    return True


def test_html_formatter_empty():
    """测试无质疑数据的 HTML 生成"""
    summary = CritiqueSummary(
        total_critiques=0,
        high_risk=0,
        medium_risk=0,
        low_risk=0,
        dimensions_covered=[],
    )

    result = CritiqueResult(
        summary=summary,
        critiques=[],
        record_text_preview="患者病历内容...",
    )

    # 生成 HTML
    html = HTMLFormatter.format(result)

    # 验证基本结构
    assert "<!DOCTYPE html>" in html
    assert "未发现明显质疑点" in html or "empty-state" in html

    print("✓ 空结果 HTML 测试通过")
    return True


def test_html_to_file():
    """测试输出到文件"""
    import tempfile
    import os

    summary = CritiqueSummary(total_critiques=1, high_risk=1, medium_risk=0, low_risk=0)
    critiques = [
        CritiqueItem(
            dimension="diagnosis_evidence",
            risk_level="high",
            quote="测试引用",
            location="第1行",
            suggestion="测试建议",
            confidence=0.9,
        )
    ]
    result = CritiqueResult(summary=summary, critiques=critiques)

    # 创建临时文件
    with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False, encoding="utf-8") as f:
        filepath = f.name

    try:
        HTMLFormatter.to_file(result, filepath)

        # 验证文件存在且有内容
        assert os.path.exists(filepath)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        assert len(content) > 100
        assert "<!DOCTYPE html>" in content

        print(f"✓ 文件输出测试通过: {filepath}")
    finally:
        if os.path.exists(filepath):
            os.remove(filepath)


if __name__ == "__main__":
    print("=" * 50)
    print("HTML Formatter 测试")
    print("=" * 50)

    test_html_formatter_with_data()
    test_html_formatter_empty()
    test_html_to_file()

    print("\n所有测试通过！")