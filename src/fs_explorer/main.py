"""
CLI entry point for the FsExplorer agent.

Provides a command-line interface for running filesystem exploration tasks
with rich, detailed output showing each step of the workflow.
"""

import json
import asyncio
import os
from datetime import datetime
from pathlib import Path

from typer import Typer, Option, Argument, Context, BadParameter, Exit
from typing import Annotated, Any
from rich.markdown import Markdown
from rich.panel import Panel
from rich.console import Console
from rich.table import Table
from rich.text import Text

from .cli_messages import cli_label
from .embeddings import EmbeddingProvider
from .index_config import resolve_db_path
from .indexing import IndexingPipeline, SchemaDiscovery
from .storage import DuckDBStorage
from .agent import set_index_context, clear_index_context
from .workflow import (
    workflow,
    InputEvent,
    ToolCallEvent,
    GoDeeperEvent,
    AskHumanEvent,
    HumanAnswerEvent,
    get_agent,
    reset_agent,
)
from .exploration_trace import ExplorationTrace, extract_cited_sources

app = Typer()
schema_app = Typer(help="管理已索引语料库的元数据 Schema。")
app.add_typer(schema_app, name="schema")


# Tool icons for visual distinction
TOOL_ICONS = {
    "scan_folder": "📂",
    "preview_file": "👁️",
    "parse_file": "📖",
    "read": "📄",
    "grep": "🔍",
    "glob": "🔎",
    "semantic_search": "🧠",
    "get_document": "📚",
    "list_indexed_documents": "🗂️",
}

# Phase detection based on tool usage
PHASE_DESCRIPTIONS = {
    "scan_folder": ("阶段 1", "并行文档扫描", "cyan"),
    "preview_file": ("阶段 1/2", "快速预览", "cyan"),
    "parse_file": ("阶段 2", "深度阅读", "green"),
    "read": ("读取", "文本文件", "blue"),
    "grep": ("搜索", "模式匹配", "yellow"),
    "glob": ("查找", "文件搜索", "yellow"),
    "semantic_search": ("索引", "语义检索", "magenta"),
    "get_document": ("索引", "文档获取", "green"),
    "list_indexed_documents": ("索引", "语料列表", "blue"),
}


def _load_metadata_profile(path_value: str | None) -> dict[str, Any] | None:
    if path_value is None:
        return None
    resolved = Path(path_value).expanduser().resolve()
    if not resolved.exists() or not resolved.is_file():
        raise BadParameter(f"未找到元数据配置文件：{resolved}")
    try:
        payload = json.loads(resolved.read_text())
    except json.JSONDecodeError as exc:
        raise BadParameter(
            f"元数据配置文件不是有效 JSON：{resolved}"
        ) from exc
    if not isinstance(payload, dict):
        raise BadParameter("元数据配置 JSON 必须是对象。")
    return payload


def format_tool_panel(event: ToolCallEvent, step_number: int) -> Panel:
    """Create a richly formatted panel for a tool call event."""
    tool_name = event.tool_name
    icon = TOOL_ICONS.get(tool_name, "🔧")
    phase_info = PHASE_DESCRIPTIONS.get(tool_name, ("操作", "工具调用", "yellow"))
    phase_label, phase_desc, color = phase_info

    # Build the content
    lines = []

    # Tool and target info
    if "directory" in event.tool_input:
        target = event.tool_input["directory"]
        lines.append(f"**目标目录：** `{target}`")
    elif "file_path" in event.tool_input:
        target = event.tool_input["file_path"]
        lines.append(f"**目标文件：** `{target}`")

    # Additional parameters
    other_params = {
        k: v for k, v in event.tool_input.items() if k not in ("directory", "file_path")
    }
    if other_params:
        lines.append(f"**参数：** `{json.dumps(other_params)}`")

    lines.append("")
    lines.append("---")
    lines.append("")

    # Reasoning (this is the key part for visibility)
    lines.append("**智能体推理：**")
    lines.append("")
    lines.append(event.reason)

    content = "\n".join(lines)

    # Create title with step number and phase
    title = f"{icon} Step {step_number}: {tool_name} [{phase_label}: {phase_desc}]"

    return Panel(
        Markdown(content),
        title=title,
        title_align="left",
        border_style=f"bold {color}",
        padding=(1, 2),
    )


def format_navigation_panel(event: GoDeeperEvent, step_number: int) -> Panel:
    """Create a panel for directory navigation events."""
    content = f"""**进入目录：** `{event.directory}`

---

**智能体推理：**

{event.reason}
"""
    return Panel(
        Markdown(content),
        title=f"📁 Step {step_number}: 进入子目录",
        title_align="left",
        border_style="bold magenta",
        padding=(1, 2),
    )


def print_workflow_header(console: Console, task: str, folder: str) -> None:
    """Print a header showing the task being executed."""
    console.print()
    header = Table.grid(padding=(0, 2))
    header.add_column(style="bold cyan", justify="right")
    header.add_column()

    header.add_row("🤖 FsExplorer 智能体", "")
    header.add_row("📋 任务：", task)
    header.add_row("📁 文件夹：", folder)
    header.add_row("🕐 开始时间：", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    console.print(
        Panel(
            header,
            border_style="bold blue",
            title="开始探索",
            title_align="left",
        )
    )
    console.print()


def print_workflow_summary(
    console: Console,
    agent,
    step_count: int,
    trace: ExplorationTrace,
    cited_sources: list[str],
) -> None:
    """Print a summary of the workflow execution."""
    usage = agent.token_usage

    # Create summary table
    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold", justify="right")
    summary.add_column()

    summary.add_row("总步骤：", str(step_count))
    summary.add_row("API 调用：", str(usage.api_calls))
    summary.add_row("扫描文档：", str(usage.documents_scanned))
    summary.add_row("解析文档：", str(usage.documents_parsed))
    summary.add_row("", "")
    summary.add_row("输入 Token：", f"{usage.prompt_tokens:,}")
    summary.add_row("输出 Token：", f"{usage.completion_tokens:,}")
    summary.add_row("Token 合计：", f"{usage.total_tokens:,}")
    summary.add_row("", "")

    # Cost calculation
    input_cost, output_cost, total_cost = usage._calculate_cost()
    summary.add_row("预估输入费用：", f"${input_cost:.4f}")
    summary.add_row("预估输出费用：", f"${output_cost:.4f}")
    summary.add_row("预估总费用：", f"${total_cost:.4f}")

    console.print()
    console.print(
        Panel(
            summary,
            title="📊 执行摘要",
            title_align="left",
            border_style="bold blue",
        )
    )

    if trace.step_path:
        path_markdown = "\n".join(f"- `{entry}`" for entry in trace.step_path)
        console.print()
        console.print(
            Panel(
                Markdown(path_markdown),
                title="🧭 探索路径",
                title_align="left",
                border_style="bold cyan",
            )
        )

    referenced_documents = trace.sorted_documents()
    if referenced_documents:
        docs_markdown = "\n".join(f"- `{doc}`" for doc in referenced_documents)
        console.print()
        console.print(
            Panel(
                Markdown(docs_markdown),
                title="📚 已引用文档（工具调用）",
                title_align="left",
                border_style="bold green",
            )
        )

    if cited_sources:
        sources_markdown = "\n".join(f"- `{source}`" for source in cited_sources)
        console.print()
        console.print(
            Panel(
                Markdown(sources_markdown),
                title="🔖 引用来源（最终答案）",
                title_align="left",
                border_style="bold yellow",
            )
        )


async def run_workflow(
    task: str,
    folder: str = ".",
    *,
    use_index: bool = False,
    db_path: str | None = None,
) -> None:
    """
    Execute the exploration workflow with detailed step-by-step output.

    Args:
        task: The user's task/question to answer.
    """
    console = Console()
    resolved_folder = os.path.abspath(folder)
    if not os.path.exists(resolved_folder) or not os.path.isdir(resolved_folder):
        console.print(
            Panel(
                Text(f"目录不存在：{resolved_folder}", style="bold red"),
                title="❌ 错误",
                title_align="left",
                border_style="bold red",
            )
        )
        return

    resolved_db_path: str | None = None
    index_storage: DuckDBStorage | None = None
    if use_index:
        resolved_db_path = resolve_db_path(db_path)
        storage = DuckDBStorage(resolved_db_path)
        corpus_id = storage.get_corpus_id(resolved_folder)
        if corpus_id is None:
            console.print(
                Panel(
                    Text(
                        "此文件夹尚未建立索引。"
                        "请先运行 `explore index <folder>`。",
                        style="bold red",
                    ),
                    title="❌ Missing Index",
                    title_align="left",
                    border_style="bold red",
                )
            )
            return
        index_storage = storage
        set_index_context(resolved_folder, resolved_db_path)
    else:
        clear_index_context()

    try:
        # Reset agent for fresh state
        reset_agent()

        # Print header
        print_workflow_header(console, task, resolved_folder)
        trace = ExplorationTrace(root_directory=resolved_folder)

        step_number = 0
        handler = workflow.run(
            start_event=InputEvent(
                task=task,
                folder=resolved_folder,
                use_index=use_index,
            )
        )

        with console.status(status="[bold cyan]🔄 正在分析任务...") as status:
            async for event in handler.stream_events():
                if isinstance(event, ToolCallEvent):
                    step_number += 1
                    resolved_document_path: str | None = None
                    if event.tool_name == "get_document":
                        doc_id = event.tool_input.get("doc_id")
                        if (
                            index_storage is not None
                            and isinstance(doc_id, str)
                            and doc_id
                        ):
                            document = index_storage.get_document(doc_id=doc_id)
                            if document and not document["is_deleted"]:
                                resolved_document_path = str(document["absolute_path"])

                    trace.record_tool_call(
                        step_number=step_number,
                        tool_name=event.tool_name,
                        tool_input=event.tool_input,
                        resolved_document_path=resolved_document_path,
                    )

                    # Update status based on tool
                    icon = TOOL_ICONS.get(event.tool_name, "🔧")
                    if event.tool_name == "scan_folder":
                        status.update(
                            f"[bold cyan]{icon} Scanning documents in parallel..."
                        )
                    elif event.tool_name == "parse_file":
                        status.update(
                            f"[bold green]{icon} Reading document in detail..."
                        )
                    elif event.tool_name == "preview_file":
                        status.update(f"[bold cyan]{icon} Quick preview of document...")
                    elif event.tool_name == "semantic_search":
                        status.update(f"[bold magenta]{icon} Searching index...")
                    elif event.tool_name == "get_document":
                        status.update(f"[bold green]{icon} Reading indexed document...")
                    elif event.tool_name == "list_indexed_documents":
                        status.update(f"[bold blue]{icon} Listing indexed documents...")
                    else:
                        status.update(
                            f"[bold yellow]{icon} Executing {event.tool_name}..."
                        )

                    # Print the detailed panel
                    panel = format_tool_panel(event, step_number)
                    console.print(panel)
                    console.print()

                    status.update("[bold cyan]🔄 Processing results...")
                elif isinstance(event, GoDeeperEvent):
                    step_number += 1
                    trace.record_go_deeper(
                        step_number=step_number, directory=event.directory
                    )
                    panel = format_navigation_panel(event, step_number)
                    console.print(panel)
                    console.print()
                    status.update("[bold cyan]🔄 Exploring directory...")

                elif isinstance(event, AskHumanEvent):
                    status.stop()
                    console.print()

                    # Create a nice prompt panel
                    question_panel = Panel(
                        Markdown(
                            f"**问题：** {event.question}\n\n**询问原因：** {event.reason}"
                        ),
                        title="❓ Human Input Required",
                        title_align="left",
                        border_style="bold red",
                    )
                    console.print(question_panel)

                    answer = console.input("[bold cyan]你的回答：[/] ")
                    while answer.strip() == "":
                        console.print("[bold red]请输入回答。[/]")
                        answer = console.input("[bold cyan]你的回答：[/] ")

                    handler.ctx.send_event(HumanAnswerEvent(response=answer.strip()))
                    console.print()
                    status.start()
                    status.update("[bold cyan]🔄 Processing your response...")

            # Get final result
            result = await handler
            status.update("[bold green]✨ Preparing final answer...")
            await asyncio.sleep(0.1)
            status.stop()

        # Print final result with prominent styling
        console.print()
        if result.final_result:
            final_panel = Panel(
                Markdown(result.final_result),
                title="✅ 最终答案",
                title_align="left",
                border_style="bold green",
                padding=(1, 2),
            )
            console.print(final_panel)
        elif result.error:
            error_panel = Panel(
                Text(result.error, style="bold red"),
                title="❌ 错误",
                title_align="left",
                border_style="bold red",
            )
            console.print(error_panel)

        # Print workflow summary
        agent = get_agent()
        cited_sources = extract_cited_sources(result.final_result)
        print_workflow_summary(console, agent, step_number, trace, cited_sources)
    finally:
        clear_index_context()


@app.callback(invoke_without_command=True)
def main(
    ctx: Context,
    task: Annotated[
        str | None,
        Option(
            "--task",
            "-t",
            help="智能体在所选文件夹中执行的任务或提问。",
        ),
    ] = None,
    folder: Annotated[
        str,
        Option(
            "--folder",
            "-f",
            help="要探索的文件夹，默认为当前目录。",
        ),
    ] = ".",
    use_index: Annotated[
        bool,
        Option(
            "--use-index",
            help="本次运行启用索引检索（需先建立索引）。",
        ),
    ] = False,
    db_path: Annotated[
        str | None,
        Option("--db-path", help="DuckDB 索引文件路径。"),
    ] = None,
) -> None:
    """
    使用智能体探索文档，构建索引并管理元数据 Schema。

    Backward-compatible mode:
    - `explore --task "..." [--folder ...]`
    """
    if ctx.invoked_subcommand is not None:
        return

    if task is None or not task.strip():
        raise BadParameter("未指子命令时必须提供 `--task`。")

    effective_use_index = use_index
    if (
        not effective_use_index
        and os.getenv("FS_EXPLORER_AUTO_INDEX", "").strip() == "1"
    ):
        try:
            resolved_folder = os.path.abspath(folder)
            resolved_db = resolve_db_path(db_path)
            storage = DuckDBStorage(resolved_db, read_only=True, initialize=False)
            if storage.get_corpus_id(resolved_folder) is not None:
                effective_use_index = True
            storage.close()
        except Exception:
            pass

    asyncio.run(
        run_workflow(task, folder, use_index=effective_use_index, db_path=db_path)
    )


@app.command("index")
def index_command(
    folder: Annotated[
        str,
        Argument(help="要递归索引的文件夹。"),
    ] = ".",
    db_path: Annotated[
        str | None,
        Option("--db-path", help="DuckDB 索引文件路径。"),
    ] = None,
    discover_schema: Annotated[
        bool,
        Option(
            "--discover-schema",
            help="自动发现元数据 Schema 并设为当前语料库的激活 Schema。",
        ),
    ] = False,
    schema_name: Annotated[
        str | None,
        Option("--schema-name", help="按名称使用已保存的 Schema。"),
    ] = None,
    with_metadata: Annotated[
        bool,
        Option(
            "--with-metadata",
            help=(
                "启用 langextract 元数据提取（需要 API Key）。"
                "若未显式指定 --discover-schema，也会自动启用 Schema 发现。"
            ),
        ),
    ] = False,
    metadata_profile_path: Annotated[
        str | None,
        Option(
            "--metadata-profile",
            help=(
                "定义 langextract 动态元数据字段与提示词的 JSON 配置文件路径。"
                "隐含 --with-metadata。"
            ),
        ),
    ] = None,
    with_embeddings: Annotated[
        bool,
        Option(
            "--with-embeddings",
            help="为已索引片段生成向量嵌入（需要 GOOGLE_API_KEY）。",
        ),
    ] = False,
) -> None:
    """为文件夹构建或刷新索引。"""
    console = Console()
    resolved_db_path = resolve_db_path(db_path)
    storage = DuckDBStorage(resolved_db_path)

    embedding_provider: EmbeddingProvider | None = None
    if with_embeddings:
        try:
            embedding_provider = EmbeddingProvider()
        except ValueError as exc:
            raise BadParameter(str(exc)) from exc

    pipeline = IndexingPipeline(
        storage=storage,
        embedding_provider=embedding_provider,
    )
    metadata_profile = _load_metadata_profile(metadata_profile_path)
    effective_with_metadata = with_metadata or metadata_profile is not None

    if effective_with_metadata and metadata_profile is None:
        console.print(
            "[bold cyan]🔍 正在分析语料库以生成元数据配置...[/]"
        )

    try:
        effective_discover_schema = discover_schema or effective_with_metadata
        result = pipeline.index_folder(
            folder,
            discover_schema=effective_discover_schema,
            schema_name=schema_name,
            with_metadata=effective_with_metadata,
            metadata_profile=metadata_profile,
        )
    except ValueError as exc:
        raise BadParameter(str(exc)) from exc

    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold", justify="right")
    summary.add_column()
    summary.add_row(cli_label("db_path"), resolved_db_path)
    summary.add_row(cli_label("corpus_id"), result.corpus_id)
    summary.add_row(cli_label("indexed_files"), str(result.indexed_files))
    summary.add_row(cli_label("skipped_files"), str(result.skipped_files))
    summary.add_row(cli_label("deleted_files"), str(result.deleted_files))
    summary.add_row(cli_label("chunks_written"), str(result.chunks_written))
    summary.add_row(cli_label("active_documents"), str(result.active_documents))
    summary.add_row(cli_label("embeddings_written"), str(result.embeddings_written))
    summary.add_row(cli_label("schema_used"), result.schema_used or cli_label("none"))
    summary.add_row(
        cli_label("metadata_mode"),
        "langextract" if effective_with_metadata else "heuristic",
    )
    if metadata_profile_path:
        profile_label = str(Path(metadata_profile_path).expanduser().resolve())
    elif effective_with_metadata:
        profile_label = cli_label("auto_discovered")
    else:
        profile_label = cli_label("none")
    summary.add_row(cli_label("metadata_profile"), profile_label)

    console.print(Panel(summary, title=cli_label("index_complete"), border_style="bold green"))


@app.command("query")
def query_command(
    task: Annotated[
        str,
        Option(
            "--task",
            "-t",
            help="使用索引检索回答的问题。",
        ),
    ],
    folder: Annotated[
        str,
        Option(
            "--folder",
            "-f",
            help="要查询索引的文件夹。",
        ),
    ] = ".",
    db_path: Annotated[
        str | None,
        Option("--db-path", help="DuckDB 索引文件路径。"),
    ] = None,
) -> None:
    """启用索引检索运行智能体。"""
    asyncio.run(run_workflow(task, folder, use_index=True, db_path=db_path))


@schema_app.command("discover")
def schema_discover_command(
    folder: Annotated[
        str,
        Argument(help="用于 Schema 发现的文件夹。"),
    ] = ".",
    db_path: Annotated[
        str | None,
        Option("--db-path", help="DuckDB 索引文件路径。"),
    ] = None,
    name: Annotated[
        str | None,
        Option("--name", help="覆盖自动发现的 Schema 名称。"),
    ] = None,
    activate: Annotated[
        bool,
        Option(
            "--activate/--no-activate",
            help="是否设为该语料库的激活 Schema。",
        ),
    ] = True,
    with_metadata: Annotated[
        bool,
        Option(
            "--with-metadata",
            help="在发现的 Schema 中包含 langextract 元数据字段。",
        ),
    ] = False,
    metadata_profile_path: Annotated[
        str | None,
        Option(
            "--metadata-profile",
            help=(
                "定义 langextract 动态元数据字段与提示词的 JSON 配置文件路径。"
                "隐含 --with-metadata。"
            ),
        ),
    ] = None,
) -> None:
    """自动发现并保存文件夹的元数据 Schema。"""
    console = Console()
    resolved_folder = str(os.path.abspath(folder))
    if not os.path.isdir(resolved_folder):
        raise BadParameter(f"目录不存在：{resolved_folder}")

    resolved_db_path = resolve_db_path(db_path)
    storage = DuckDBStorage(resolved_db_path)
    corpus_id = storage.get_or_create_corpus(resolved_folder)
    metadata_profile = _load_metadata_profile(metadata_profile_path)
    effective_with_metadata = with_metadata or metadata_profile is not None

    if effective_with_metadata and metadata_profile is None:
        console.print(
            "[bold cyan]🔍 正在分析语料库以生成元数据配置...[/]"
        )

    discovery = SchemaDiscovery()
    discovered = discovery.discover_from_folder(
        resolved_folder,
        with_langextract=effective_with_metadata,
        metadata_profile=metadata_profile,
    )
    schema_name = name or str(
        discovered.get("name", f"auto_{os.path.basename(resolved_folder)}")
    )
    discovered["name"] = schema_name
    schema_id = storage.save_schema(
        corpus_id=corpus_id,
        name=schema_name,
        schema_def=discovered,
        is_active=activate,
    )

    output = Table.grid(padding=(0, 2))
    output.add_column(style="bold", justify="right")
    output.add_column()
    output.add_row(cli_label("db_path"), resolved_db_path)
    output.add_row(cli_label("corpus_id"), corpus_id)
    output.add_row(cli_label("schema_id"), schema_id)
    output.add_row(cli_label("schema_name"), schema_name)
    output.add_row(cli_label("active"), cli_label("yes") if activate else cli_label("no"))
    output.add_row(cli_label("field_count"), str(len(discovered.get("fields", []))))
    output.add_row(
        cli_label("metadata_mode"), "langextract" if effective_with_metadata else "heuristic"
    )
    if metadata_profile_path:
        profile_label = str(Path(metadata_profile_path).expanduser().resolve())
    elif effective_with_metadata:
        profile_label = cli_label("auto_discovered")
    else:
        profile_label = cli_label("none")
    output.add_row(cli_label("metadata_profile"), profile_label)

    console.print(Panel(output, title=cli_label("schema_saved"), border_style="bold cyan"))
    console.print_json(json.dumps(discovered, indent=2))


@schema_app.command("show")
def schema_show_command(
    folder: Annotated[
        str,
        Argument(help="要列出 Schema 的文件夹。"),
    ] = ".",
    db_path: Annotated[
        str | None,
        Option("--db-path", help="DuckDB 索引文件路径。"),
    ] = None,
) -> None:
    """列出文件夹语料库中已保存的 Schema。"""
    console = Console()
    resolved_folder = str(os.path.abspath(folder))
    resolved_db_path = resolve_db_path(db_path)
    storage = DuckDBStorage(resolved_db_path)

    corpus_id = storage.get_corpus_id(resolved_folder)
    if corpus_id is None:
        console.print(
            Panel(
                f"未找到该文件夹的语料库：{resolved_folder}\n请先运行 `explore index {resolved_folder}`。",
                title="⚠️ 无语料库",
                border_style="bold yellow",
            )
        )
        raise Exit(code=1)

    schemas = storage.list_schemas(corpus_id=corpus_id)
    if not schemas:
        console.print(
            Panel(
                f"语料库 {corpus_id} 下没有已保存的 Schema",
                title="⚠️ 无 Schema",
                border_style="bold yellow",
            )
        )
        raise Exit(code=1)

    table = Table(title=f"文件夹 Schema：{resolved_folder}")
    table.add_column("名称")
    table.add_column("激活")
    table.add_column("创建时间")
    table.add_column("字段数")

    for schema in schemas:
        table.add_row(
            schema.name,
            "是" if schema.is_active else "否",
            schema.created_at,
            str(len(schema.schema_def.get("fields", []))),
        )

    console.print(table)
