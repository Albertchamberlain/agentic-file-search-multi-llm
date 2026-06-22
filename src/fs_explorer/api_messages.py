"""Localized API error messages."""

from __future__ import annotations

from .locale import use_chinese

_MESSAGES = {
    "path_not_found": ("Path not found", "路径不存在"),
    "not_a_directory": ("Not a directory", "不是有效目录"),
    "permission_denied": ("Permission denied", "没有访问权限"),
    "ui_not_found": ("UI not found", "未找到界面文件"),
    "invalid_folder": ("Invalid folder: {path}", "无效文件夹：{path}"),
    "no_index": ("No index found for this folder.", "该文件夹尚未建立索引。"),
    "no_index_ws": (
        "No index found for the selected folder. Run explore index <folder> first.",
        "所选文件夹尚未建立索引，请先运行 explore index <folder>。",
    ),
    "no_task": ("No task provided", "未提供查询任务"),
}


def api_msg(key: str, **kwargs: str) -> str:
    en, zh = _MESSAGES[key]
    template = zh if use_chinese() else en
    return template.format(**kwargs) if kwargs else template