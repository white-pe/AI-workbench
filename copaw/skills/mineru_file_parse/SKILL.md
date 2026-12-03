---
name: mineru_file_parse
description: >-
  调用预置脚本将 PDF/Office/图片等解析为 Markdown：本地路径或 URL 输入，
  结果写入 --output/--output-dir，stdout 返回 NDJSON 摘要。用于需 MinerU 解析且应减少手写 HTTP 代码的场景。
metadata:
  requires:
    bins: [python3, pip]
---

# MinerU 文件解析（智能体即用脚本）

若你只能读到本文件，**请直接执行本目录下的 `scripts/parse.py`**，不要自行编写 multipart HTTP 客户端。

将 PDF、图片、DOCX、PPTX、XLSX 提交给 MinerU 同步接口 `POST /file_parse`，把 Markdown 写入指定路径；标准输出为 **NDJSON**（每输入一行摘要）。

请求字段与 OpenAPI 对齐，见同目录 [`openapi.json`](openapi.json)。响应 JSON 的 `status` / `results` / `md_content` 等字段 **OpenAPI 未定义 schema**，脚本按既有运行时契约解析（见下文「响应约定」）。

---

## 何时使用

- 需要把 **PDF / 图片 / .docx / .xlsx / .pptx** 转为 Markdown 供后续步骤使用。
- MinerU 服务地址已**写死在** `scripts/mineru_client.py` 的 `MINERU_BASE_URL`；智能体**勿**自行配置环境变量或改写 URL。

**不在本技能范围**：旧版 `.doc` / `.xls` / `.ppt`（须先转换为可解析格式）；MinerU 异步任务链 `/tasks`（v1 脚本未实现）。

---

## 首次准备

在技能根目录（含 `SKILL.md` 的目录）执行：

```bash
pip install -r requirements.txt
```

读超时建议不小于 **180 秒**；大文档可用 `--timeout` 调高。换 MinerU 宿主时由运维修改 `scripts/mineru_client.py` 中的 `MINERU_BASE_URL`，不是智能体任务。

---

## 智能体工作流（必须遵守）

**禁止**手写 `multipart/form-data` 或自行拼装 MinerU HTTP 请求。固定三步：

1. **准备输入**
   - 本地文件：直接作为 positional 参数。
   - URL：使用 `--url`（可重复），或先 `GET` 落盘再传路径。
2. **执行脚本**（在技能根目录）：

```bash
# 单文件
python scripts/parse.py /path/to/report.pdf --output /path/to/report.md

# 多文件
python scripts/parse.py a.pdf b.pdf --output-dir /path/to/parsed/

# URL
python scripts/parse.py --url https://example.com/a.pdf --output ./a.md

# 更长超时
python scripts/parse.py doc.pdf --output doc.md --timeout 300
```

3. **消费结果**
   - 逐行读取 **stdout** 的 NDJSON，确认每行 `"ok": true`。
   - 用 `read_file`（或等价工具）读取行内 `"outputPath"` 指向的 `.md`，作为下游输入。
   - **不要**把完整 Markdown 原文 echo 进对话（可能含敏感信息）。

---

## 命令参数

| 参数 | 说明 |
|------|------|
| positional `files` | 一个或多个本地文件路径 |
| `--url` | 可重复；下载后参与解析 |
| `--output` | 单输入时的输出 `.md` 路径（与 `--output-dir` 二选一） |
| `--output-dir` | 多输入时的输出目录，生成 `{stem}.md` |
| `--timeout` | HTTP 超时秒数，默认 `180` |

校验规则：

- 必须恰好指定 `--output` 或 `--output-dir` 之一。
- **单输入** → 必须 `--output`；**多输入** → 必须 `--output-dir`。
- 至少一个输入（positional 和/或 `--url`）。

多文件时脚本 **单次 POST** 上传全部文件，从同一 `results` 按文件名 stem 拆分。

---

## stdout NDJSON 摘要

每输入一行 JSON，例如：

```json
{"ok":true,"source":"/path/report.pdf","stem":"report","outputPath":"/out/report.md","charCount":12345,"mineruStatus":"completed"}
```

失败示例：

```json
{"ok":false,"source":"https://example.com/x.pdf","stem":"x","error":"results empty","mineruStatus":"failed","httpStatus":200}
```

| 字段 | 含义 |
|------|------|
| `ok` | 该输入是否成功落盘 |
| `source` | 原始本地路径或 URL |
| `stem` | 文件名去扩展名（对应 `results` 键） |
| `outputPath` | 写入的 Markdown 路径 |
| `charCount` | 成功时正文字符数 |
| `mineruStatus` | MinerU 响应 `status` |
| `error` | 失败原因 |
| `httpStatus` | HTTP 层状态码（如有） |

**退出码**：`0` 全部成功；`1` 至少一项失败（成功项仍可能已写盘）；`2` 参数错误或依赖未安装（如缺少 httpx）。

---

## 响应约定（运行时）

OpenAPI 未描述 `200` 响应体结构。脚本按以下规则从 JSON 取正文：

1. `status` 为 `completed`（大小写不敏感）表示完成态；其它状态仍可能带部分 `results`。
2. `results` 为对象，键通常为上传文件名 **去扩展名**（`report.pdf` → `report`）；未命中时取第一个子对象。
3. 每个子对象正文优先级：`md_content` → `text` → `markdown`。
4. `results` 缺失或为空 → 该输入失败。

HTTP `422` 时解析 FastAPI `detail` 数组写入 `error`。

---

## 安全与运维

- 勿向不可信日志打印完整响应正文或 Markdown 原文。
- 注意上传大小与并发；超时用 `--timeout` 调整。
- 当前集成 **无** `Authorization`；若网关要求鉴权，需部署方扩展脚本（v1 未包含）。

---

## CoPaw 挂载

将本目录 **整包** 复制到智能体工作区：

```text
.../skills/mineru_file_parse/
├── SKILL.md
├── openapi.json
├── requirements.txt
└── scripts/
    ├── parse.py
    └── mineru_client.py
```

首次挂载后在工作区执行 `pip install -r requirements.txt` 即可；`MINERU_BASE_URL` 随技能脚本一并发布，无需智能体侧配置。

**后续升级**：在 CoPaw 宿主机执行 `cd backend && uv run python ../deploy/scripts/sync_copaw_linli_skills.py --env prod --role all`（与协议 Skill 同一脚本，无需额外参数）。脚本会刷新技能池与**已挂载**工作区中的整包目录；未首次挂载的智能体不会被自动推送。
