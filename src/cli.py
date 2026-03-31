"""CLI - 病历自我防御预检器命令行工具"""
import sys
import os
import logging
from pathlib import Path
from typing import Optional, List

import click

# 添加 src 目录到路径以便导入
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.critique_engine import CritiqueEngine, CritiqueEngineOptions
from src.config import get_config, AppConfig
from src.formatters import JSONFormatter, MarkdownFormatter, TerminalFormatter, HTMLFormatter, BatchFormatter, BatchReport
from src.models import DIMENSION_NAMES
from src.cli_interactive import interactive as interactive_cmd


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# 版本信息
VERSION = "0.1.0"


class AliasedGroup(click.Group):
    """支持命令别名"""

    def get_command(self, ctx, cmd_name):
        # 支持别名
        aliases = {
            "i": "inspect",
            "ins": "inspect",
            "v": "version",
            "--version": "version",
        }
        if cmd_name in aliases:
            cmd_name = aliases[cmd_name]
        return super().get_command(ctx, cmd_name)


@click.group(cls=AliasedGroup, invoke_without_command=True)
@click.version_option(version=VERSION, prog_name="emr-pre-defense")
@click.pass_context
def cli(ctx):
    """病历自我防御预检器

    输入病历文本，LLM 扮演上级医生角色，生成「哪些地方会被质疑」的可操作预检清单。
    """
    pass


@cli.command("inspect", short_help="检查病历文本")
@click.argument("input_source", required=False)
@click.option(
    "--output", "-o",
    type=click.Choice(["json", "markdown", "terminal", "html"]),
    default="terminal",
    help="输出格式"
)
@click.option(
    "--model", "-m",
    "model_name",
    default=None,
    help="指定 LLM 模型（如 gpt-4o、claude-3-5-sonnet）"
)
@click.option(
    "--dimensions", "-d",
    "dimensions",
    default=None,
    help="指定关注维度，逗号分隔（默认为全部维度）"
)
@click.option(
    "--confidence-threshold", "-c",
    "confidence_threshold",
    default=0.5,
    type=float,
    help="置信度阈值（0-1），过滤低置信度质疑"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="显示详细信息"
)
@click.option(
    "--engine", "-e",
    type=click.Choice(["auto", "llm", "rule"]),
    default="auto",
    help="引擎选择：auto（自动）、llm（仅LLM）、rule（仅规则引擎）"
)
@click.option(
    "--no-cache",
    is_flag=True,
    help="禁用缓存"
)
@click.option(
    "--output-file", "-f",
    "output_file",
    type=click.Path(),
    default=None,
    help="输出到文件"
)
def inspect(
    input_source: Optional[str],
    output: str,
    model_name: Optional[str],
    dimensions: Optional[str],
    confidence_threshold: float,
    verbose: bool,
    engine: str,
    no_cache: bool,
    output_file: Optional[str],
):
    """检查病历文本

    INPUT_SOURCE: 病历文件路径或直接传入病历文本。
    如果未指定，则从标准输入读取。
    """
    # 读取病历文本
    record_text = _read_input(input_source)
    if not record_text:
        click.echo("错误: 未提供病历文本", err=True)
        click.echo("使用方式: emr-pre-defense inspect <病历文件> 或 echo '病历文本' | emr-pre-defense inspect")
        sys.exit(1)

    # 解析维度
    dimension_list = None
    if dimensions:
        dimension_list = [d.strip() for d in dimensions.split(",")]
        # 验证维度有效性
        for dim in dimension_list:
            if dim not in DIMENSION_NAMES:
                valid_dims = ", ".join(DIMENSION_NAMES.keys())
                click.echo(f"错误: 无效维度 '{dim}'，有效维度: {valid_dims}", err=True)
                sys.exit(1)

    # 构建引擎选项
    options = CritiqueEngineOptions(
        dimensions=dimension_list,
        confidence_threshold=confidence_threshold,
        engine=engine,
        model_name=model_name,
        enable_cache=not no_cache,
    )

    # 显示配置信息
    if verbose:
        click.echo(f"模型: {model_name or 'auto'}")
        click.echo(f"输出格式: {output}")
        click.echo(f"引擎: {engine}")
        if dimension_list:
            click.echo(f"关注维度: {', '.join(dimension_list)}")
        click.echo(f"置信度阈值: {confidence_threshold}")
        click.echo("-" * 60)

    # 执行检查
    try:
        engine_instance = CritiqueEngine(options)
        result = engine_instance.generate_critique(record_text, options)

        # 格式化输出
        output_text = _format_output(result, output, verbose)

        # 输出到文件或 stdout
        if output_file:
            _write_output_file(output_file, output_text, output)
            click.echo(f"结果已保存到: {output_file}")
        else:
            click.echo(output_text)

    except Exception as e:
        logger.error(f"检查失败: {e}")
        click.echo(f"错误: {e}", err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


@cli.command("version", short_help="显示版本信息")
def version():
    """显示版本信息"""
    click.echo(f"emr-pre-defense {VERSION}")
    click.echo("病历自我防御预检器")


@cli.command("clear-cache", short_help="清理缓存")
@click.option("--all", "clear_all", is_flag=True, help="清理所有缓存")
@click.option("--info", "show_info", is_flag=True, help="显示缓存统计信息")
def clear_cache(clear_all: bool, show_info: bool):
    """清理缓存文件

    默认清理过期缓存（24小时），使用 --all 清理所有缓存。
    """
    from src.cache import CacheManager

    cache_manager = CacheManager()

    # 显示缓存信息
    if show_info:
        info = cache_manager.get_cache_info()
        click.echo(f"缓存目录: {info['cache_dir']}")
        click.echo(f"总文件数: {info['total_files']}")
        click.echo(f"过期文件: {info['expired_count']}")
        size_mb = info['total_size'] / (1024 * 1024) if info['total_size'] > 0 else 0
        click.echo(f"总大小: {size_mb:.2f} MB")
        return

    if clear_all:
        count = cache_manager.clear_all()
        click.echo(f"已清理所有缓存: {count} 个文件")
    else:
        count = cache_manager.clear_expired()
        click.echo(f"已清理 {count} 个过期缓存文件")


@cli.command("batch", short_help="批量处理病历文件")
@click.argument("directory", type=click.Path(exists=True))
@click.option(
    "--pattern", "-p",
    default="*.txt",
    help="文件匹配模式（glob），默认 *.txt"
)
@click.option(
    "--output", "-o",
    type=click.Choice(["json", "markdown", "terminal"]),
    default="terminal",
    help="输出格式"
)
@click.option(
    "--output-file", "-f",
    "output_file",
    type=click.Path(),
    default=None,
    help="汇总报告输出文件路径"
)
@click.option(
    "--parallel", "-n",
    "parallel",
    default=4,
    type=int,
    help="并发处理数，默认 4"
)
@click.option(
    "--engine", "-e",
    type=click.Choice(["auto", "llm", "rule"]),
    default="auto",
    help="引擎选择：auto（自动）、llm（仅LLM）、rule（仅规则引擎）"
)
@click.option(
    "--model", "-m",
    "model_name",
    default=None,
    help="指定 LLM 模型"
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
def batch(
    directory: str,
    pattern: str,
    output: str,
    output_file: str,
    parallel: int,
    engine: str,
    model_name: Optional[str],
    no_cache: bool,
    verbose: bool,
):
    """批量处理目录下所有病历文件

    DIRECTORY: 包含病历文件的目录路径

    示例:
        emr-pre-defense batch ./data/
        emr-pre-defense batch ./data/ --pattern "*.txt"
        emr-pre-defense batch ./data/ -n 8 -o json -f report.json
    """
    import asyncio
    import glob
    import time
    from pathlib import Path

    # 查找匹配的文件
    search_pattern = os.path.join(directory, pattern)
    files = sorted(glob.glob(search_pattern))

    if not files:
        click.echo(f"未找到匹配的文件: {pattern} (在 {directory})", err=True)
        return

    click.echo(f"找到 {len(files)} 个文件，开始批量处理...")
    if verbose:
        click.echo(f"并发数: {parallel}, 引擎: {engine}, 模式: {pattern}")
        click.echo("-" * 60)

    # 创建报告对象
    batch_report = BatchReport()

    # 异步处理
    async def process_files():
        import asyncio
        from functools import partial

        semaphore = asyncio.Semaphore(parallel)

        async def process_one(file_path: str) -> tuple:
            """处理单个文件"""
            async with semaphore:
                try:
                    # 在线程池中运行同步的 critique 生成
                    loop = asyncio.get_event_loop()
                    result = await loop.run_in_executor(
                        None,
                        partial(_process_single_file, file_path, engine, model_name, no_cache)
                    )
                    return (file_path, result, None)
                except Exception as e:
                    return (file_path, None, str(e))

        # 并发处理所有文件
        tasks = [process_one(f) for f in files]

        # 使用 Rich 进度条
        try:
            from rich.progress import Progress, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn

            with Progress(
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                TimeElapsedColumn(),
            ) as progress:
                task = progress.add_task(f"处理 {len(files)} 个文件...", total=len(files))

                for coro in asyncio.as_completed(tasks):
                    file_path, result, error = await coro
                    batch_report.add_result(file_path, result, error)
                    progress.update(task, advance=1)

                    # 实时显示进度
                    if verbose and result:
                        click.echo(f"  ✅ {os.path.basename(file_path)}: {result.summary.total_critiques}质疑")

        except ImportError:
            # 无 Rich 时的简单进度
            for i, coro in enumerate(asyncio.as_completed(tasks), 1):
                file_path, result, error = await coro
                batch_report.add_result(file_path, result, error)
                click.echo(f"[{i}/{len(files)}] {os.path.basename(file_path)}", nl=False)
                if result:
                    click.echo(f": {result.summary.total_critiques}质疑")
                else:
                    click.echo(f": ❌ {error}")

    # 运行异步处理
    if hasattr(asyncio, 'WindowsSelectorEventLoopPolicy'):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(process_files())

    # 输出汇总报告
    click.echo("")
    click.echo("=" * 60)
    click.echo("  批量预检完成")
    click.echo("=" * 60)

    if output == "json":
        report_text = BatchFormatter.format_json(batch_report)
    elif output == "markdown":
        report_text = BatchFormatter.format_markdown(batch_report)
    else:
        report_text = BatchFormatter.format_summary(batch_report)

    # 输出到文件或 stdout
    if output_file:
        Path(output_file).write_text(report_text, encoding="utf-8")
        click.echo(f"汇总报告已保存到: {output_file}")
    else:
        click.echo(report_text)


def _process_single_file(
    file_path: str,
    engine: str,
    model_name: Optional[str],
    no_cache: bool,
):
    """在同步上下文中处理单个文件"""
    from src.critique_engine import CritiqueEngine, CritiqueEngineOptions

    record_text = Path(file_path).read_text(encoding="utf-8")
    if len(record_text.strip()) < 10:
        raise ValueError("病历文本过短")

    options = CritiqueEngineOptions(
        engine=engine,
        model_name=model_name,
        enable_cache=not no_cache,
    )

    engine_instance = CritiqueEngine(options)
    result = engine_instance.generate_critique(record_text, options)
    return result


def _read_input(input_source: Optional[str]) -> str:
    """读取输入文本"""
    if input_source is None:
        # 从 stdin 读取
        if sys.stdin.isatty():
            return ""
        return sys.stdin.read()

    # 检查是否是文件路径
    path = Path(input_source)
    if path.exists() and path.is_file():
        return path.read_text(encoding="utf-8")

    # 直接作为文本
    return input_source


def _format_output(result, output_format: str, verbose: bool) -> str:
    """格式化输出"""
    if output_format == "json":
        return JSONFormatter.format(result, pretty=True)
    elif output_format == "markdown":
        # verbose controls whether to include the record preview
        return MarkdownFormatter.format(result, include_preview=verbose)
    elif output_format == "html":
        return HTMLFormatter.format(result)
    else:  # terminal
        return TerminalFormatter.format(result, verbose=verbose)


def _write_output_file(filepath: str, content: str, output_format: str):
    """写入输出文件"""
    path = Path(filepath)

    # 根据格式添加扩展名
    if not path.suffix:
        ext_map = {
            "json": ".json",
            "markdown": ".md",
            "html": ".html",
            "terminal": ".txt",
        }
        path = path.with_suffix(ext_map.get(output_format, ".txt"))

    path.write_text(content, encoding="utf-8")


# 注册交互模式命令
cli.add_command(interactive_cmd)


# 直接运行支持
if __name__ == "__main__":
    cli()
