"""Compact action-format instructions for OpenAI-compatible models."""

from ..locale import use_chinese

_ACTION_SCHEMA_ZH = """
你必须只输出一个 JSON 对象，包含 `action` 和 `reason` 两个字段。

任务完成时使用 stop：
{"action": {"final_result": "带引用的最终答案"}, "reason": "为何可以结束"}

调用工具：
{"action": {"tool_name": "scan_folder", "tool_input": [{"parameter_name": "directory", "parameter_value": "/path"}]}, "reason": "调用原因"}

进入子目录：
{"action": {"directory": "/path/to/subdir"}, "reason": "进入原因"}

向用户提问：
{"action": {"question": "你的问题"}, "reason": "为何需要用户输入"}

允许的 tool_name：
read, grep, glob, scan_folder, preview_file, parse_file, semantic_search, get_document, list_indexed_documents

规则：
- 只输出 JSON，不要用 markdown 代码块包裹。
- tool_input 必须是 [{"parameter_name": ..., "parameter_value": ...}] 数组。
- 只有在能够回答用户任务时才使用 stop。
- reason 与 final_result 请使用与用户任务相同的语言（默认中文）。
"""

_ACTION_SCHEMA_EN = """
You MUST respond with exactly one JSON object containing `action` and `reason`.

Stop when you have the final answer:
{"action": {"final_result": "Your answer with citations"}, "reason": "Why you are done"}

Call a tool:
{"action": {"tool_name": "scan_folder", "tool_input": [{"parameter_name": "directory", "parameter_value": "/path"}]}, "reason": "Why this tool"}

Navigate into a subdirectory:
{"action": {"directory": "/path/to/subdir"}, "reason": "Why go deeper"}

Ask the user a clarifying question:
{"action": {"question": "Your question"}, "reason": "Why you need input"}

Allowed tool_name values:
read, grep, glob, scan_folder, preview_file, parse_file, semantic_search, get_document, list_indexed_documents

Rules:
- Output JSON only. No markdown fences.
- tool_input must be a list of {"parameter_name": ..., "parameter_value": ...} objects.
- Use stop only when you can answer the user's task.
"""


def action_schema_instructions() -> str:
    """Return JSON action format guidance for chat-completions backends."""
    return _ACTION_SCHEMA_ZH if use_chinese() else _ACTION_SCHEMA_EN