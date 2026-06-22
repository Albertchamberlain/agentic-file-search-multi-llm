"""Localized CLI labels and panel titles."""

from __future__ import annotations

from .locale import use_chinese

_LABELS: dict[str, tuple[str, str]] = {
    "index_complete": ("📦 Index Complete", "📦 索引完成"),
    "schema_saved": ("🧩 Schema Saved", "🧩 Schema 已保存"),
    "db_path": ("DB Path:", "数据库路径："),
    "corpus_id": ("Corpus ID:", "语料库 ID："),
    "indexed_files": ("Indexed Files:", "已索引文件："),
    "skipped_files": ("Skipped Files:", "跳过文件："),
    "deleted_files": ("Deleted Files:", "删除文件："),
    "chunks_written": ("Chunks Written:", "写入片段："),
    "active_documents": ("Active Documents:", "有效文档："),
    "embeddings_written": ("Embeddings Written:", "写入嵌入："),
    "schema_used": ("Schema Used:", "使用 Schema："),
    "metadata_mode": ("Metadata Mode:", "元数据模式："),
    "metadata_profile": ("Metadata Profile:", "元数据配置："),
    "schema_id": ("Schema ID:", "Schema ID："),
    "schema_name": ("Schema Name:", "Schema 名称："),
    "active": ("Active:", "已激活："),
    "field_count": ("Field Count:", "字段数："),
    "none": ("<none>", "<无>"),
    "auto_discovered": ("<auto-discovered>", "<自动发现>"),
    "yes": ("True", "是"),
    "no": ("False", "否"),
}


def cli_label(key: str) -> str:
    en, zh = _LABELS[key]
    return zh if use_chinese() else en