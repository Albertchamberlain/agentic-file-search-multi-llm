# Agentic File Search（中文说明）

> 基于 [run-llama/fs-explorer](https://github.com/run-llama/fs-explorer) 与 [PromtEngineer/agentic-file-search](https://github.com/PromtEngineer/agentic-file-search)。

AI 驱动的文档搜索智能体，像人一样浏览文件：扫描、推理、跟踪交叉引用。不同于依赖预计算嵌入的传统 RAG，本系统动态在文档间导航以寻找答案。

英文文档见 [README.md](README.md)。LLM 配置详见 [PROVIDERS.md](PROVIDERS.md)。

## 为何选择 Agentic Search？

传统 RAG 的局限：
- **分块丢失上下文** — 切分文档会破坏章节间关系
- **交叉引用不可见** — 「见附录 B」对向量检索没有意义
- **相似度 ≠ 相关性** — 语义匹配容易漏掉逻辑关联

本系统采用 **三阶段策略**：
1. **并行扫描** — 一次性预览文件夹内全部文档
2. **深度阅读** — 仅对相关文档做完整解析
3. **回溯** — 跟随交叉引用回到先前跳过的文档

## 功能

- 6 种工具：`scan_folder`、`preview_file`、`parse_file`、`read`、`grep`、`glob`
- 文档格式：PDF、DOCX、PPTX、XLSX、HTML、Markdown（Docling 解析）
- **多 LLM**：Google Gemini、硅基流动、OpenAI 兼容 API
- **中文界面**：Web UI、CLI、智能体提示与错误信息（`FS_EXPLORER_LOCALE=zh-CN`，默认）
- Web UI：WebSocket 实时流式输出
- 答案含引用来源

## 安装

```bash
git clone https://github.com/Albertchamberlain/agentic-file-search-multi-llm.git
cd agentic-file-search-multi-llm
uv pip install .
```

## 配置

复制 `.env.example` 为 `.env`：

```bash
FS_EXPLORER_LOCALE=zh-CN
FS_EXPLORER_LLM_PROVIDER=siliconflow
SILICONFLOW_API_KEY=你的密钥
FS_EXPLORER_LLM_MODEL=Qwen/Qwen2.5-72B-Instruct
FS_EXPLORER_LLM_BASE_URL=https://api.siliconflow.cn/v1
```

恢复英文界面：`FS_EXPLORER_LOCALE=en`

## 使用

### 命令行

```bash
uv run explore --task "data/test_acquisition/ 中的收购价格是多少？"
uv run explore index ./documents
uv run explore query --task "有哪些财务条款？" --folder ./documents
```

### Web 界面

```bash
uv run uvicorn fs_explorer.server:app --host 127.0.0.1 --port 8000
```

浏览器打开 http://127.0.0.1:8000 ，或使用 `start-ui.ps1`（Windows）。

## 环境变量

| 变量 | 说明 |
|------|------|
| `FS_EXPLORER_LOCALE` | 界面语言，`zh-CN`（默认）或 `en` |
| `FS_EXPLORER_LLM_PROVIDER` | `google` / `siliconflow` / `openai` |
| `FS_EXPLORER_LLM_MODEL` | 模型名称 |
| `FS_EXPLORER_LLM_BASE_URL` | OpenAI 兼容 API 地址 |
| `FS_EXPLORER_AUTO_INDEX` | 设为 `1` 时自动启用索引检索 |

## 测试

```bash
uv run pytest
```

单元测试默认使用 `FS_EXPLORER_LOCALE=en`。
