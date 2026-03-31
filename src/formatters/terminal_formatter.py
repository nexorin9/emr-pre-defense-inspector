"""Terminal Formatter - 终端彩色输出（使用 Rich 库）"""
from typing import Optional

from ..models import CritiqueResult, CritiqueItem, CritiqueSummary, RiskLevel, DIMENSION_NAMES


def _rich_available() -> bool:
    """检查 Rich 库是否可用"""
    try:
        from rich import __version__
        return True
    except ImportError:
        return False


class TerminalFormatter:
    """终端格式化器（使用 Rich 库）"""

    @staticmethod
    def format(result: CritiqueResult, verbose: bool = False) -> str:
        """
        格式化为终端彩色输出

        Args:
            result: 质疑结果
            verbose: 是否显示详细信息

        Returns:
            格式化后的字符串（包含 ANSI 转义序列）
        """
        if not _rich_available():
            # Fallback to plain text if Rich is not installed
            return TerminalFormatter._format_plain(result, verbose)

        from rich.console import Console
        from rich.panel import Panel
        from rich.table import Table
        from rich.text import Text
        from rich.progress import Progress, BarColumn, TextColumn
        from rich.layout import Layout
        from rich.syntax import Syntax
        import io

        console = Console(file=io.StringIO(), width=120, force_terminal=True)

        # 标题
        console.print(Panel.fit(
            "[bold blue]病历自我防御预检报告[/bold blue]",
            border_style="blue"
        ))

        # 摘要表格
        TerminalFormatter._print_summary_table(console, result.summary)

        # 风险分布条
        TerminalFormatter._print_risk_bar(console, result.summary)

        # 质疑列表
        if result.critiques:
            TerminalFormatter._print_critiques(console, result.critiques, verbose)

        return console.file.getvalue()

    @staticmethod
    def _print_summary_table(console, summary: CritiqueSummary) -> None:
        """打印摘要表格"""
        from rich.table import Table

        table = Table(show_header=True, header_style="bold magenta", box=None)
        table.add_column("指标", style="cyan")
        table.add_column("数值", justify="right", style="green")

        table.add_row("质疑总数", str(summary.total_critiques))
        table.add_row("🔴 高风险", str(summary.high_risk))
        table.add_row("🟡 中风险", str(summary.medium_risk))
        table.add_row("🟢 低风险", str(summary.low_risk))
        table.add_row("涉及维度", str(len(summary.dimensions_covered)))

        console.print(table)
        console.print()

    @staticmethod
    def _print_risk_bar(console, summary: CritiqueSummary) -> None:
        """打印风险分布条形图"""
        from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn

        total = summary.total_critiques
        if total == 0:
            console.print("[green]✅ 无质疑项，病历质量良好[/green]\n")
            return

        # 构造进度条样式
        high_width = int(summary.high_risk / total * 40)
        medium_width = int(summary.medium_risk / total * 40)
        low_width = int(summary.low_risk / total * 40)

        bar = "[red]" + "█" * high_width + "[/red]"
        bar += "[yellow]" + "█" * medium_width + "[/yellow]"
        bar += "[green]" + "█" * low_width + "[/green]"

        console.print(f"风险分布: {bar}")
        console.print(
            f"  [red]高[/red] {summary.high_risk:3d}  "
            f"[yellow]中[/yellow] {summary.medium_risk:3d}  "
            f"[green]低[/green] {summary.low_risk:3d}"
        )
        console.print()

    @staticmethod
    def _print_critiques(console, critiques: list, verbose: bool = False) -> None:
        """打印质疑清单"""
        from rich.panel import Panel
        from rich.tree import Tree

        risk_colors = {
            RiskLevel.HIGH.value: "red",
            RiskLevel.MEDIUM.value: "yellow",
            RiskLevel.LOW.value: "green",
        }

        risk_labels = {
            RiskLevel.HIGH.value: "🔴 高风险",
            RiskLevel.MEDIUM.value: "🟡 中风险",
            RiskLevel.LOW.value: "🟢 低风险",
        }

        # 按风险等级分组
        by_risk = {"high": [], "medium": [], "low": []}
        for c in critiques:
            by_risk.get(c.risk_level, by_risk["low"]).append(c)

        for risk_level in ["high", "medium", "low"]:
            items = by_risk[risk_level]
            if not items:
                continue

            color = risk_colors.get(risk_level, "white")
            label = risk_labels.get(risk_level, risk_level)
            label_text = f"[bold {color}]{label}[/bold {color}] ({len(items)} 项)"

            tree = Tree(label_text)

            for i, item in enumerate(items, 1):
                dim_name = DIMENSION_NAMES.get(item.dimension, item.dimension)
                confidence = item.confidence

                # 置信度颜色
                if confidence >= 0.8:
                    conf_color = "green"
                elif confidence >= 0.5:
                    conf_color = "yellow"
                else:
                    conf_color = "red"

                conf_str = f"[{conf_color}]{confidence:.0%}[/{conf_color}]"

                item_text = f"[bold cyan]{i}.[/bold cyan] [bold]{dim_name}[/bold] {conf_str}"
                if verbose:
                    item_text += f"\n  位置: {item.location}\n  引用: {item.quote[:60]}...\n  建议: {item.suggestion}"
                else:
                    item_text += f" - {item.suggestion[:50]}..."

                tree.add(item_text)

            console.print(tree)
            console.print()

    @staticmethod
    def _format_plain(result: CritiqueResult, verbose: bool = False) -> str:
        """纯文本降级输出（无 Rich 库时）"""
        lines = []
        summary = result.summary

        lines.append("=" * 60)
        lines.append("  病历自我防御预检报告")
        lines.append("=" * 60)
        lines.append(f"质疑总数: {summary.total_critiques}")
        lines.append(f"  高风险: {summary.high_risk}")
        lines.append(f"  中风险: {summary.medium_risk}")
        lines.append(f"  低风险: {summary.low_risk}")
        lines.append("-" * 60)

        if not result.critiques:
            lines.append("✅ 无质疑项，病历质量良好")
            return "\n".join(lines)

        for i, item in enumerate(result.critiques, 1):
            dim_name = DIMENSION_NAMES.get(item.dimension, item.dimension)
            risk_marker = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(item.risk_level, "⚪")

            lines.append(f"{i}. {risk_marker} [{item.risk_level.upper()}] {dim_name}")
            lines.append(f"   位置: {item.location}")
            lines.append(f"   置信度: {item.confidence:.0%}")
            if verbose:
                lines.append(f"   引用: {item.quote}")
            lines.append(f"   建议: {item.suggestion}")
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    def print_interactive(result: CritiqueResult) -> None:
        """
        直接打印到终端（交互式）

        Args:
            result: 质疑结果
        """
        if _rich_available():
            from rich.console import Console
            from rich.panel import Panel
            from rich.table import Table
            from rich import print as rprint

            console = Console()
            TerminalFormatter._print_summary_table(console, result.summary)
            TerminalFormatter._print_risk_bar(console, result.summary)
            TerminalFormatter._print_critiques(console, result.critiques, verbose=True)
        else:
            print(TerminalFormatter._format_plain(result, verbose=True))

    @staticmethod
    def format_compact(result: CritiqueResult) -> str:
        """
        单行紧凑格式

        Args:
            result: 质疑结果

        Returns:
            紧凑格式字符串
        """
        s = result.summary
        return (
            f"预检报告: {s.total_critiques}质疑 "
            f"[🔴{s.high_risk} 🟡{s.medium_risk} 🟢{s.low_risk}]"
        )
