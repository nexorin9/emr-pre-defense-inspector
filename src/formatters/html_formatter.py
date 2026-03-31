"""HTML Formatter - HTML可视化报告格式化器"""
from pathlib import Path
from typing import Dict, List

import jinja2

from ..models import CritiqueResult, CritiqueItem, CritiqueSummary, DIMENSION_NAMES


class HTMLFormatter:
    """HTML 格式化器"""

    # 风险标签映射
    RISK_LISK_LABELS = {
        "high": "高风险",
        "medium": "中风险",
        "low": "低风险",
    }

    @staticmethod
    def _generate_pie_chart_svg(summary: CritiqueSummary) -> str:
        """生成 SVG 饼图"""
        total = summary.total_critiques
        if total == 0:
            return '<text x="100" y="100" text-anchor="middle" fill="#666">无数据</text>'

        high = summary.high_risk
        medium = summary.medium_risk
        low = summary.low_risk

        # 计算角度
        high_angle = (high / total) * 360 if total > 0 else 0
        medium_angle = (medium / total) * 360 if total > 0 else 0
        low_angle = (low / total) * 360 if total > 0 else 0

        # SVG 饼图路径
        def describe_arc(cx: float, cy: float, r: float, start_angle: float, end_angle: float) -> str:
            """生成扇形路径"""
            if end_angle - start_angle >= 360:
                # 完整圆
                return f"M {cx} {cy - r} A {r} {r} 0 1 1 {cx - 0.001} {cy - r} Z"

            start_rad = (start_angle - 90) * 3.14159 / 180
            end_rad = (end_angle - 90) * 3.14159 / 180

            x1 = cx + r * np.cos(start_rad)  # noqa: F821
            y1 = cy + r * np.sin(start_rad)
            x2 = cx + r * np.cos(end_rad)
            y2 = cy + r * np.sin(end_rad)

            large_arc = 1 if (end_angle - start_angle) > 180 else 0

            return f"M {cx} {cy} L {x1} {y1} A {r} {r} 0 {large_arc} 1 {x2} {y2} Z"

        # 由于无法导入 numpy，我们使用简化的方法直接生成 SVG
        # 使用多个 path 元素表示不同颜色的扇形

        paths = []
        colors = ["#dc3545", "#ffc107", "#28a745"]  # high, medium, low
        values = [high, medium, low]
        current_angle = 0

        for i, (color, value) in enumerate(zip(colors, values)):
            if value == 0:
                continue

            angle = (value / total) * 360
            if angle >= 360:
                # 完整圆
                paths.append(f'<circle cx="100" cy="100" r="80" fill="{color}"/>')
            else:
                # 计算扇形
                start_angle = current_angle
                end_angle = current_angle + angle

                # 使用简化的弧线绘制
                start_rad = (start_angle - 90) * 3.14159 / 180
                end_rad = (end_angle - 90) * 3.14159 / 180

                cx, cy, r = 100, 100, 80
                x1 = cx + r * np.cos(start_rad)  # noqa: F821
                y1 = cy + r * np.sin(start_rad)
                x2 = cx + r * np.cos(end_rad)
                y2 = cy + r * np.sin(end_rad)

                large_arc = 1 if angle > 180 else 0

                if angle > 180:
                    paths.append(f'<path d="M {cx} {cy} L {x1} {y1} A {r} {r} 0 1 1 {x2} {y2} Z" fill="{color}"/>')
                else:
                    paths.append(f'<path d="M {cx} {cy} L {x1} {y1} A {r} {r} 0 0 1 {x2} {y2} Z" fill="{color}"/>')

            current_angle = end_angle

        # 添加图例
        legend_items = []
        if high > 0:
            legend_items.append(f'<rect x="10" y="195" width="12" height="12" fill="#dc3545"/><text x="28" y="206" font-size="12" fill="currentColor">高风险 {high}</text>')
        if medium > 0:
            legend_items.append(f'<rect x="80" y="195" width="12" height="12" fill="#ffc107"/><text x="98" y="206" font-size="12" fill="currentColor">中风险 {medium}</text>')
        if low > 0:
            legend_items.append(f'<rect x="150" y="195" width="12" height="12" fill="#28a745"/><text x="168" y="206" font-size="12" fill="currentColor">低风险 {low}</text>')

        legend_svg = f'<g transform="translate(0, 0)">' + ''.join(legend_items) + '</g>'

        return ''.join(paths) + legend_svg

    @staticmethod
    def _generate_pie_chart_svg_v2(summary: CritiqueSummary) -> str:
        """生成 SVG 饼图（简化版本，不使用numpy）"""
        total = summary.total_critiques
        if total == 0:
            return '<text x="100" y="110" text-anchor="middle" font-size="14" fill="#666">无质疑项</text>'

        high = summary.high_risk
        medium = summary.medium_risk
        low = summary.low_risk

        # 颜色
        colors = {
            "high": "#dc3545",
            "medium": "#ffc107",
            "low": "#28a745",
        }

        # 中心点
        cx, cy, r = 100, 100, 80

        # 计算累积角度（从顶部开始，顺时针）
        # 我们直接生成 path

        # 简化方法：将饼图分成最多 36 个扇区（每10度一个），根据比例分配颜色
        import math

        def polar_to_cartesian(cx, cy, r, angle_deg):
            angle_rad = (angle_deg - 90) * math.pi / 180
            x = cx + r * math.cos(angle_rad)
            y = cy + r * math.sin(angle_rad)
            return x, y

        def describe_arc_simple(cx, cy, r, start_angle, end_angle):
            """生成简单扇形路径"""
            if end_angle <= start_angle:
                return ""

            # 确保不超过360度
            if end_angle > 360:
                end_angle = 360

            x1, y1 = polar_to_cartesian(cx, cy, r, start_angle)
            x2, y2 = polar_to_cartesian(cx, cy, r, end_angle)

            # 判断是否使用大半弧
            sweep = end_angle - start_angle
            large_arc = 1 if sweep > 180 else 0

            if sweep >= 360:
                # 完整圆
                return f'<circle cx="{cx}" cy="{cy}" r="{r * 0.6}" fill="currentColor" opacity="0.1"/>'

            return f'M {cx} {cy} L {x1} {y1} A {r} {r} 0 {large_arc} 1 {x2} {y2} Z'

        segments = []
        cumulative = 0

        if high > 0:
            angle = (high / total) * 360
            segments.append((colors["high"], cumulative, cumulative + angle, high))
            cumulative += angle

        if medium > 0:
            angle = (medium / total) * 360
            segments.append((colors["medium"], cumulative, cumulative + angle, medium))
            cumulative += angle

        if low > 0:
            angle = (low / total) * 360
            segments.append((colors["low"], cumulative, cumulative + angle, low))
            cumulative += angle

        paths = []
        for color, start, end, count in segments:
            if count > 0:
                path_d = describe_arc_simple(cx, cy, r, start, end)
                if path_d:
                    paths.append(f'<path d="{path_d}" fill="{color}"/>')

        # 添加中心文字
        center_text = f'<text x="{cx}" y="{cy - 5}" text-anchor="middle" font-size="24" font-weight="bold" fill="currentColor">{total}</text>'
        center_text += f'<text x="{cx}" y="{cy + 15}" text-anchor="middle" font-size="12" fill="#666">质疑总数</text>'

        # 图例
        legend_y = 205
        legend_items = []
        legend_x = [10, 80, 150]

        if high > 0:
            legend_items.append(f'<rect x="{legend_x[0]}" y="{legend_y}" width="12" height="12" fill="{colors["high"]}"/><text x="{legend_x[0] + 18}" y="{legend_y + 11}" font-size="11" fill="currentColor">高 {high}</text>')
        if medium > 0:
            legend_items.append(f'<rect x="{legend_x[1]}" y="{legend_y}" width="12" height="12" fill="{colors["medium"]}"/><text x="{legend_x[1] + 18}" y="{legend_y + 11}" font-size="11" fill="currentColor">中 {medium}</text>')
        if low > 0:
            legend_items.append(f'<rect x="{legend_x[2]}" y="{legend_y}" width="12" height="12" fill="{colors["low"]}"/><text x="{legend_x[2] + 18}" y="{legend_y + 11}" font-size="11" fill="currentColor">低 {low}</text>')

        legend_svg = '<g>' + ''.join(legend_items) + '</g>'

        # 内圈（白色覆盖形成环形）
        inner_circle = f'<circle cx="{cx}" cy="{cy}" r="50" fill="var(--card-bg)"/>'

        return ''.join(paths) + inner_circle + center_text + legend_svg

    @staticmethod
    def _generate_bar_chart_svg(critiques: List[CritiqueItem]) -> str:
        """生成 SVG 条形图（各维度质疑数量）"""
        import math

        # 统计各维度数量
        dimension_counts: Dict[str, int] = {}
        for item in critiques:
            dim_name = DIMENSION_NAMES.get(item.dimension, item.dimension)
            dimension_counts[dim_name] = dimension_counts.get(dim_name, 0) + 1

        if not dimension_counts:
            return '<text x="200" y="100" text-anchor="middle" font-size="14" fill="#666">无数据</text>'

        # 排序：按数量降序
        sorted_dims = sorted(dimension_counts.items(), key=lambda x: x[1], reverse=True)

        # 图表尺寸
        chart_width = 350
        chart_height = 200
        bar_height = 25
        bar_spacing = 8
        label_width = 100
        margin_left = label_width + 10
        margin_top = 20
        margin_bottom = 30

        max_count = max(dimension_counts.values()) if dimension_counts else 1
        available_width = chart_width - margin_left - 50

        bars = []
        current_y = margin_top

        colors = ["#dc3545", "#ffc107", "#28a745", "#007bff", "#6f42c1", "#17a2b8", "#fd7e14", "#6c757d"]

        for i, (dim_name, count) in enumerate(sorted_dims):
            # 计算条形宽度
            bar_width = int((count / max_count) * available_width) if max_count > 0 else 0

            # 标签
            label_x = 0
            bars.append(f'<text x="{label_x}" y="{current_y + bar_height - 5}" font-size="11" fill="currentColor" text-anchor="start">{dim_name[:6]}</text>')

            # 条形
            color = colors[i % len(colors)]
            bars.append(f'<rect x="{margin_left}" y="{current_y}" width="{bar_width}" height="{bar_height}" fill="{color}" rx="3"/>')

            # 数值
            bars.append(f'<text x="{margin_left + bar_width + 5}" y="{current_y + bar_height - 5}" font-size="11" fill="currentColor">{count}</text>')

            current_y += bar_height + bar_spacing

        # 计算总高度
        total_height = current_y + margin_bottom

        svg = f'<svg viewBox="0 0 {chart_width} {max(total_height, 150)}" style="width: 100%;">'
        svg += ''.join(bars)
        svg += '</svg>'

        return svg

    @staticmethod
    def format(result: CritiqueResult) -> str:
        """
        格式化为 HTML 报告

        Args:
            result: 质疑结果

        Returns:
            HTML 格式字符串
        """
        # 获取模板路径
        template_dir = Path(__file__).parent.parent.parent / "templates"
        env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(template_dir)),
            autoescape=True,
        )

        template = env.get_template("report.html")

        # 准备数据
        pie_chart = HTMLFormatter._generate_pie_chart_svg_v2(result.summary)
        bar_chart = HTMLFormatter._generate_bar_chart_svg(result.critiques)

        # 渲染
        return template.render(
            summary=result.summary,
            critiques=result.critiques,
            record_text_preview=result.record_text_preview,
            pie_chart_svg=pie_chart,
            bar_chart_svg=bar_chart,
            dimension_names=DIMENSION_NAMES,
            risk_labels=HTMLFormatter.RISK_LISK_LABELS,
        )

    @staticmethod
    def to_file(result: CritiqueResult, filepath: str) -> None:
        """
        输出到 HTML 文件

        Args:
            result: 质疑结果
            filepath: 文件路径
        """
        html_content = HTMLFormatter.format(result)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html_content)