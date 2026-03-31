"""交互式 CLI - 病历自我防御预检器交互模式"""
import sys
import os
import time
from pathlib import Path
from typing import Optional, List
from datetime import datetime

import click

from src.critique_engine import CritiqueEngine, CritiqueEngineOptions
from src.formatters import TerminalFormatter, JSONFormatter
from src.config import get_config


# 最小触发分析的字符数
MIN_CHUNK_SIZE = 100


class InteractiveSession:
    """交互式会话管理"""

    def __init__(
        self,
        model_name: Optional[str] = None,
        dimensions: Optional[List[str]] = None,
        confidence_threshold: float = 0.5,
        engine: str = "auto",
        enable_cache: bool = True,
    ):
        self.model_name = model_name
        self.dimensions = dimensions
        self.confidence_threshold = confidence_threshold
        self.engine = engine
        self.enable_cache = enable_cache

        self.buffer = ""  # 当前输入缓冲区
        self.history: List[dict] = []  # 历史记录
        self.start_time = datetime.now()
        self.chunk_count = 0

    def add_text(self, text: str) -> Optional[dict]:
        """添加文本到缓冲区，当缓冲区达到阈值时返回分析结果"""
        self.buffer += text + "\n"

        # 检查是否达到触发阈值
        if len(self.buffer.strip()) >= MIN_CHUNK_SIZE:
            return self._analyze_buffer()
        return None

    def _analyze_buffer(self) -> dict:
        """分析当前缓冲区"""
        self.chunk_count += 1
        chunk_text = self.buffer.strip()
        self.buffer = ""  # 清空缓冲区

        # 构建引擎选项
        options = CritiqueEngineOptions(
            dimensions=self.dimensions,
            confidence_threshold=self.confidence_threshold,
            engine=self.engine,
            model_name=self.model_name,
            enable_cache=self.enable_cache,
        )

        # 执行分析
        try:
            engine_instance = CritiqueEngine(options)
            result = engine_instance.generate_critique(chunk_text, options)

            # 记录到历史
            record = {
                "chunk_id": self.chunk_count,
                "text": chunk_text[:200] + "..." if len(chunk_text) > 200 else chunk_text,
                "text_length": len(chunk_text),
                "result": result,
                "timestamp": datetime.now().isoformat(),
            }
            self.history.append(record)

            return {
                "chunk_id": self.chunk_count,
                "text_length": len(chunk_text),
                "result": result,
                "summary": result.summary,
            }
        except Exception as e:
            return {
                "chunk_id": self.chunk_count,
                "text_length": len(chunk_text),
                "error": str(e),
            }

    def flush_buffer(self) -> Optional[dict]:
        """强制分析缓冲区（退出时使用）"""
        if len(self.buffer.strip()) > 0:
            return self._analyze_buffer()
        return None

    def get_summary(self) -> dict:
        """获取会话统计"""
        return {
            "total_chunks": self.chunk_count,
            "history_count": len(self.history),
            "buffer_remaining": len(self.buffer.strip()),
            "duration": (datetime.now() - self.start_time).total_seconds(),
        }


def run_interactive_mode(
    model_name: Optional[str],
    dimensions: Optional[List[str]],
    confidence_threshold: float,
    engine: str,
    enable_cache: bool,
    verbose: bool,
):
    """运行交互式模式"""
    # 导入 rich 用于实时更新
    try:
        from rich.console import Console
        from rich.live import Live
        from rich.panel import Panel
        from rich.text import Text
        from rich.table import Table
        from rich import box
        rich_available = True
        console = Console()
    except ImportError:
        rich_available = False
        console = None

    click.echo("=" * 60)
    click.echo("  病历自我防御预检器 - 交互模式")
    click.echo("=" * 60)
    click.echo("")
    click.echo("提示：")
    click.echo("  - 每次输入病历片段（建议100字以上自动分析）")
    click.echo("  - 输入 'analyze' 或直接回车强制分析当前缓冲区")
    click.echo("  - 输入 'summary' 查看会话统计")
    click.echo("  - 输入 'history' 查看分析历史")
    click.echo("  - 输入 'quit' 或按 Ctrl+C 退出")
    click.echo("  - 输入 'save' 保存当前会话到文件")
    click.echo("")
    click.echo("-" * 60)

    # 创建会话
    session = InteractiveSession(
        model_name=model_name,
        dimensions=dimensions,
        confidence_threshold=confidence_threshold,
        engine=engine,
        enable_cache=enable_cache,
    )

    # 实时显示面板（用于 Rich 模式）
    def render_panel() -> Panel:
        """渲染当前状态面板"""
        summary = session.get_summary()
        text = Text()
        text.append(f"缓冲区: {len(session.buffer)} 字符\n", style="cyan")
        text.append(f"已分析: {summary['total_chunks']} 个片段\n", style="green")
        text.append(f"历史记录: {summary['history_count']} 条\n", style="yellow")
        text.append(f"会话时长: {summary['duration']:.0f} 秒", style="dim")

        if verbose:
            text.append(f"\n引擎: {engine}", style="dim")
            text.append(f"\n模型: {model_name or 'auto'}", style="dim")

        return Panel(text, title="当前状态", border_style="blue", box=box.ROUNDED)

    # 使用 Rich Live 更新显示
    if rich_available:
        with Live(render_panel(), console=console, refresh_per_second=4) as live:
            try:
                _interactive_loop_rich(session, live, render_panel, console, verbose)
            except KeyboardInterrupt:
                _handle_exit(session, console, rich_available)
    else:
        try:
            _interactive_loop_simple(session, verbose)
        except KeyboardInterrupt:
            _handle_exit(session, console, rich_available)


def _interactive_loop_rich(
    session: InteractiveSession,
    live,
    render_panel,
    console,
    verbose: bool,
):
    """Rich 版本的交互循环"""
    while True:
        try:
            # 读取用户输入
            user_input = console.input("\n[bold cyan]>[/bold cyan] ")

            if not user_input.strip():
                continue

            # 处理命令
            cmd = user_input.strip().lower()

            if cmd in ("quit", "exit", "q"):
                break

            elif cmd == "analyze":
                # 强制分析
                result = session.flush_buffer()
                if result:
                    _display_result(result, console, verbose)
                else:
                    console.print("[yellow]缓冲区为空，无需分析[/yellow]")
                live.update(render_panel())
                continue

            elif cmd == "summary":
                summary = session.get_summary()
                console.print("\n[bold]会话统计:[/bold]")
                console.print(f"  总片段数: {summary['total_chunks']}")
                console.print(f"  历史记录: {summary['history_count']}")
                console.print(f"  缓冲区剩余: {summary['buffer_remaining']} 字符")
                console.print(f"  会话时长: {summary['duration']:.0f} 秒")
                live.update(render_panel())
                continue

            elif cmd == "history":
                _display_history(session, console)
                live.update(render_panel())
                continue

            elif cmd == "save":
                _save_session(session, console)
                live.update(render_panel())
                continue

            elif cmd == "help":
                _show_help(console)
                live.update(render_panel())
                continue

            # 添加到缓冲区并检查是否需要分析
            result = session.add_text(user_input)
            live.update(render_panel())

            if result:
                _display_result(result, console, verbose)
                live.update(render_panel())

        except EOFError:
            break


def _interactive_loop_simple(session: InteractiveSession, verbose: bool):
    """简单版本的交互循环（无 Rich）"""
    while True:
        try:
            user_input = input("\n> ")
            cmd = user_input.strip().lower()

            if cmd in ("quit", "exit", "q"):
                break

            elif cmd == "analyze":
                result = session.flush_buffer()
                if result:
                    _display_result_simple(result)
                else:
                    print("[缓冲区为空]")
                continue

            elif cmd == "summary":
                summary = session.get_summary()
                print(f"\n会话统计:")
                print(f"  总片段数: {summary['total_chunks']}")
                print(f"  历史记录: {summary['history_count']}")
                print(f"  会话时长: {summary['duration']:.0f} 秒")
                continue

            elif cmd == "history":
                _display_history_simple(session)
                continue

            elif cmd == "save":
                _save_session_simple(session)
                continue

            elif cmd == "help":
                _show_help_simple()
                continue

            # 添加到缓冲区
            result = session.add_text(user_input)
            if result:
                _display_result_simple(result)

        except EOFError:
            break


def _display_result(result: dict, console, verbose: bool):
    """使用 Rich 显示分析结果"""
    if "error" in result:
        console.print(f"[bold red]分析失败:[/bold red] {result['error']}")
        return

    summary = result.get("summary")
    if not summary:
        return

    # 创建结果表格
    table = Table(title=f"片段 {result['chunk_id']} 分析结果", box=box.ROUNDED)
    table.add_column("维度", style="cyan", width=12)
    table.add_column("质疑数", style="yellow", justify="center")
    table.add_column("风险分布", style="white")

    # 高/中/低风险统计
    high = summary.high_risk_count
    medium = summary.medium_risk_count
    low = summary.low_risk_count
    risk_dist = f"[red]高:{high}[/red] [yellow]中:{medium}[/yellow] [green]低:{low}[/green]"

    table.add_row("总计", str(summary.total_critiques), risk_dist)

    # 按维度显示
    if summary.dimension_counts:
        for dim, count in summary.dimension_counts.items():
            risk = "?"
            if dim in summary.high_risk_by_dimension:
                risk = f"[red]高:{summary.high_risk_by_dimension.get(dim, 0)}[/red]"
            table.add_row(dim, str(count), risk)

    console.print(table)

    if verbose:
        # 显示高风险项
        if summary.high_risk_items:
            console.print("\n[bold red]高风险项:[/bold red]")
            for item in summary.high_risk_items[:3]:
                console.print(f"  - [{item.get('dimension', '?')}] {item.get('description', '')[:60]}")


def _display_result_simple(result: dict):
    """简单模式显示分析结果"""
    if "error" in result:
        print(f"[ERROR] {result['error']}")
        return

    summary = result.get("summary")
    if not summary:
        return

    print(f"\n片段 {result['chunk_id']} 分析结果:")
    print(f"  总质疑数: {summary.total_critiques}")
    print(f"  高风险: {summary.high_risk_count}, 中风险: {summary.medium_risk_count}, 低风险: {summary.low_risk_count}")

    if summary.high_risk_items:
        print("\n高风险项:")
        for item in summary.high_risk_items[:3]:
            print(f"  - [{item.get('dimension', '?')}] {item.get('description', '')[:60]}")


def _display_history(session: InteractiveSession, console):
    """显示分析历史"""
    if not session.history:
        console.print("[yellow]暂无分析历史[/yellow]")
        return

    table = Table(title="分析历史", box=box.ROUNDED)
    table.add_column("ID", style="cyan", justify="center", width=4)
    table.add_column("长度", style="dim", justify="right", width=8)
    table.add_column("质疑数", style="yellow", justify="center", width=8)
    table.add_column("时间", style="dim", width=12)

    for record in session.history[-10:]:  # 最近10条
        result = record.get("result")
        critiques = result.summary.total_critiques if result else 0
        table.add_row(
            str(record["chunk_id"]),
            str(record["text_length"]),
            str(critiques),
            record["timestamp"][11:19],
        )

    console.print(table)


def _display_history_simple(session: InteractiveSession):
    """简单模式显示历史"""
    if not session.history:
        print("[暂无分析历史]")
        return

    print(f"\n分析历史 (共 {len(session.history)} 条):")
    for record in session.history[-10:]:
        result = record.get("result")
        critiques = result.summary.total_critiques if result else 0
        print(f"  [{record['chunk_id']}] {record['text_length']}字符 -> {critiques}质疑")


def _save_session(session: InteractiveSession, console):
    """保存会话（Rich版本）"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"session_{timestamp}.json"
        filepath = Path.cwd() / filename

        # 构建保存数据
        session_data = {
            "session_info": session.get_summary(),
            "history": [
                {
                    "chunk_id": r["chunk_id"],
                    "text_length": r["text_length"],
                    "timestamp": r["timestamp"],
                    "result": r["result"].to_dict() if r.get("result") else None,
                }
                for r in session.history
            ],
            "buffer_remaining": session.buffer,
        }

        filepath.write_text(JSONFormatter.format(session_data, pretty=True), encoding="utf-8")
        console.print(f"[green]会话已保存到: {filepath}[/green]")
    except Exception as e:
        console.print(f"[red]保存失败: {e}[/red]")


def _save_session_simple(session: InteractiveSession):
    """保存会话（简单版本）"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"session_{timestamp}.json"
        filepath = Path.cwd() / filename

        session_data = {
            "session_info": session.get_summary(),
            "history": [
                {
                    "chunk_id": r["chunk_id"],
                    "text_length": r["text_length"],
                    "timestamp": r["timestamp"],
                    "result": r["result"].to_dict() if r.get("result") else None,
                }
                for r in session.history
            ],
            "buffer_remaining": session.buffer,
        }

        filepath.write_text(JSONFormatter.format(session_data, pretty=True), encoding="utf-8")
        print(f"[保存成功] {filepath}")
    except Exception as e:
        print(f"[保存失败] {e}")


def _handle_exit(session: InteractiveSession, console, rich_available: bool):
    """处理退出"""
    if rich_available:
        console.print("\n\n[bold]正在退出...[/bold]")
    else:
        print("\n\n正在退出...")

    # 检查是否有未分析的内容
    remaining = session.flush_buffer()
    if remaining:
        if rich_available:
            _display_result(remaining, console, False)
        else:
            _display_result_simple(remaining)

    # 询问是否保存
    if session.history:
        try:
            if rich_available:
                from rich.console import Console as RichConsole
                rich_console = console if hasattr(console, 'input') else RichConsole()
                answer = console.input("\n是否保存会话？(y/n): ")
            else:
                answer = input("\n是否保存会话？(y/n): ")
            if answer.lower() in ("y", "yes"):
                if rich_available:
                    _save_session(session, console)
                else:
                    _save_session_simple(session)
        except (EOFError, KeyboardInterrupt):
            pass

    if rich_available:
        console.print("[bold green]再见！[/bold green]")
    else:
        print("\n再见!")


def _show_help(console):
    """显示帮助（Rich版本）"""
    table = Table(title="交互模式命令", box=box.ROUNDED)
    table.add_column("命令", style="cyan", width=10)
    table.add_column("说明", style="white")
    table.add_row("analyze", "强制分析当前缓冲区内容")
    table.add_row("summary", "显示当前会话统计信息")
    table.add_row("history", "显示分析历史记录")
    table.add_row("save", "保存当前会话到文件")
    table.add_row("quit/exit/q", "退出交互模式（会分析剩余缓冲区）")
    table.add_row("help", "显示此帮助信息")
    console.print(table)


def _show_help_simple():
    """显示帮助（简单版本）"""
    print("\n交互模式命令:")
    print("  analyze  - 强制分析当前缓冲区内容")
    print("  summary  - 显示当前会话统计信息")
    print("  history  - 显示分析历史记录")
    print("  save     - 保存当前会话到文件")
    print("  quit/exit/q - 退出交互模式")
    print("  help     - 显示此帮助信息")


@click.command("interactive", short_help="交互式病历预检模式")
@click.option(
    "--model", "-m",
    "model_name",
    default=None,
    help="指定 LLM 模型"
)
@click.option(
    "--dimensions", "-d",
    "dimensions",
    default=None,
    help="指定关注维度，逗号分隔"
)
@click.option(
    "--confidence-threshold", "-c",
    "confidence_threshold",
    default=0.5,
    type=float,
    help="置信度阈值（0-1）"
)
@click.option(
    "--engine", "-e",
    type=click.Choice(["auto", "llm", "rule"]),
    default="auto",
    help="引擎选择"
)
@click.option(
    "--no-cache",
    is_flag=True,
    help="禁用缓存"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="显示详细信息"
)
def interactive(
    model_name: Optional[str],
    dimensions: Optional[str],
    confidence_threshold: float,
    engine: str,
    no_cache: bool,
    verbose: bool,
):
    """交互式病历预检模式

    逐段输入病历文本，实时显示预检结果。
    适合大量病历审核或需要反复修改的场景。
    """
    # 解析维度
    dimension_list = None
    if dimensions:
        from src.models import DIMENSION_NAMES
        dimension_list = [d.strip() for d in dimensions.split(",")]
        for dim in dimension_list:
            if dim not in DIMENSION_NAMES:
                click.echo(f"错误: 无效维度 '{dim}'", err=True)
                sys.exit(1)

    # 检查 rich 是否可用
    try:
        import rich
    except ImportError:
        click.echo("警告: rich 库未安装，交互体验可能受影响")
        click.echo("安装方式: pip install rich")

    # 运行交互模式
    run_interactive_mode(
        model_name=model_name,
        dimensions=dimension_list,
        confidence_threshold=confidence_threshold,
        engine=engine,
        enable_cache=not no_cache,
        verbose=verbose,
    )
