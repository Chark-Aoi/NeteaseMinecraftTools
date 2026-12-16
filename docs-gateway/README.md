# docs-gateway

把多个 Minecraft 基岩版开发文档后端收敛成 **4 个命令式 MCP 工具**，每个工具只有一个 `command` 字符串参数。开源版不改写各后端的数据获取策略：它不内置上游数据源地址，也不会代替后端自动同步；使用前要按各组件 README 自行配置数据源并确认许可。

> **免责声明**：docs-gateway 只是本地文档镜像/缓存后端的统一入口，会按需启动 `mslearn-mcp`、`mcwiki-mcp`、`mcdevdocs-mcp` 等组件。它们均非官方项目，默认不自动联网；`mcwiki-mcp` 默认禁用。使用前请阅读根目录 [DISCLAIMER.md](../DISCLAIMER.md)，自行确认目标站点条款、robots.txt、内容许可与当地法律；请勿用于批量采集、镜像或再分发。

## 四个来源

| 工具 | 来源 | 实际后端 |
| --- | --- | --- |
| `community_docs` | 社区资料库（ModAPI、事件、枚举、教程、Bedrock Wiki、bedrock.dev 格式文档、QuMod、网易旧资料、原版资产）+ 国际版 ScriptAPI 符号库 | `mcdk-assistant`，经 `mcdk-cn-bridge/bridge.py` 启动的 MCP（`minecraft_docs` / `minecraft_sapi`） |
| `netease_docs` | 网易官方 ModSDK 离线快照 + 开发指南本地镜像（手动同步；需在 mcdevdocs-mcp 配置数据源） | `modsdk_mcp_server/start_mcp.py` + `mcdevdocs-mcp` |
| `microsoft_docs` | 微软 Learn 的 Minecraft Creator 文档本地镜像（手动同步；需在 mslearn-mcp 配置数据源） | `mslearn-mcp` |
| `wiki_docs` | 中文 Minecraft Wiki 查询（默认禁用；需启用并配置 API） | `mcwiki-mcp` |

`community_docs` 的 `sapi` 前缀走国际版 ScriptAPI 符号库；`mcdk-assistant` 里的 6 个非文档工具（动画、模型、NBT、像素画、UI、Python）不在本网关里，仍在原来的 `mcdk` 连接中。`modsdk-facade` 的 `minecraft_gen` 也仍留在原连接。

## 命令格式

每个工具都只接受一个 `command` 字段，按 shell 风格解析（支持引号和 `--flag value` / `--flag=value`）：

```json
{ "name": "microsoft_docs", "arguments": { "command": "search custom weapon --limit 5" } }
```

先发 `help` 可看完整用法。通用流程是 `search` 找候选 → `open` 拿句柄（`#1` 这类）→ `read` 读章节/行范围 → `find` 在已打开页面里找字面量。句柄是各后端进程内自己的，互不冲突。

### community_docs

`command` 直接传给 mcdk 的 `minecraft_docs`（可带前导 `/`），`sapi ...` 转给 `minecraft_sapi`，`search ...` 等价 `all ...`。

- `help`
- `api|event|enum <关键词>`、`wiki <英文关键词>`、`dev <关键词>`、`qumod <关键词>`、`netease <关键词>`、`assets <关键词> [--bp|--rp]`
- `all <关键词>` / `search <关键词>`
- `read <文件路径> [--start N --end N]`、`list [目录]`、`modsdk-help`
- `sapi help` / `sapi search "spawn entity"` / `sapi symbol Player` / `sapi module @minecraft/server`

### netease_docs

- `search <关键词> [--limit N]`：同时查官方 API/事件索引（`search_api`）、官方文档（`search_docs`）、开发指南（`mcdevdocs_search`），每源默认 3 条。
- 官方：`api`、`docs`、`detail`、`file`、`section`、`tree`、`doclist`、`browse`、`version`、`guidance`、`components`、`component`、`complist`、`practice`、`pattern`、`reload`。
- 指南：`guide search|open|read|find|list|sync|status ...`。其中 `guide sync` 是手动同步，需先在 mcdevdocs-mcp 配置数据源；单次最多 50 页。

### microsoft_docs

- `search <关键词> [--limit N]`（本地镜像索引；中文路径未翻译时正文是英文，建议用英文关键词）
- `open <页面路径>`（不联网）
- `read <句柄> [章节] [--section 标题] [--from N] [--to N]`（每次最多 400 行）
- `find <句柄> <字面量> [--limit N] [--context N] [--case-sensitive] [--per-line]`
- `list [过滤词] [--filter 词] [--prefix 路径] [--limit N]`
- `sync [--full] [--force] [--concurrency 1..2]`：手动同步，需先在 mslearn-mcp 配置数据源；单次最多 100 页
- `status`

### wiki_docs

- 默认禁用；需在 mcwiki-mcp 设置 `MCWIKI_ENABLED=1` 并填写 `MCWIKI_API`，确认站点许可后再使用。
- `search <关键词> [--limit N]`
- `open <标题> | open --pageid <id>`
- `read <句柄> [章节] [--section 标题] [--from N] [--to N]`
- `find <句柄> <字面量> [--limit N] [--context N] [--case-sensitive] [--per-line]`
- `help`

## 运行与接入

要求 Node >= 20，网关自身没有 npm 依赖。后端默认从本仓库相对路径推导（仓库根即 `docs-gateway` 的上级目录）。文档源地址需在各个后端的 README 指定位置填写；网关不保存地址，也不触发自动同步。

```bash
node lib/server.js   # stdio MCP
npm test             # 单元测试（不需要真实文档源）
node test/smoke.mjs  # 真实后端冒烟（需先配置 mslearn / mcdevdocs，按需启用 mcwiki）
```

stdio 客户端配置示例（路径相对仓库根；客户端要求绝对路径时按实际位置补全）：

```json
{
  "mcpServers": {
    "docs": {
      "command": "node",
      "args": ["docs-gateway/lib/server.js"]
    }
  }
}
```

在 DSH 中可用 `mcp_connector_import_json` 导入，连接名 / serverName 用 `docs`，工具会以 `mcp__docs__community_docs`、`mcp__docs__netease_docs`、`mcp__docs__microsoft_docs`、`mcp__docs__wiki_docs` 出现。

## 进程模型

- 5 个后端子进程全部懒启动：第一次用到某个来源时才 spawn，并完成 MCP `initialize`。
- 网关自身是单进程 stdio MCP，按行 JSON-RPC（协议 `2024-11-05`），支持 `tools/list`、`tools/call`、`ping`。
- 后端连接失败时自动重启重试一次；每个工具的超时由后端类型决定（mcdk 180s、modsdk 120s、guide 120s、mslearn 180s、wiki 90s；`sync` 分别放宽到 300s / 600s）。
- 网关退出时关闭所有后端子进程。网关没有额外的后台同步任务。

## 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `DOCS_GATEWAY_ROOT` | `docs-gateway` 的上级目录 | 后端仓库根 |
| `DOCS_GATEWAY_NODE` | 当前 node | 启动 Node 后端用的解释器 |
| `DOCS_GATEWAY_MCDK_PYTHON` | `.venv/Scripts/python.exe`（不存在则 `python`） | mcdk bridge 解释器 |
| `DOCS_GATEWAY_MCDK_BRIDGE` / `DOCS_GATEWAY_MCDK_EXE` | `mcdk-cn-bridge/bridge.py` / `mcdk-assistant/mcdk-assistant.exe` | mcdk 启动路径 |
| `DOCS_GATEWAY_MODSDK_PYTHON` | `.venv/Scripts/python.exe`（不存在则 `python`） | 官方 ModSDK 后端解释器 |
| `DOCS_GATEWAY_MODSDK_SERVER` | `modsdk_mcp_server/start_mcp.py` | 官方后端入口 |
| `DOCS_GATEWAY_MCDEVDOCS_SERVER` / `MCDEVDOCS_ROOT` | `mcdevdocs-mcp/lib/server.js` / `mcdevdocs-mcp/data` | 开发指南后端 |
| `DOCS_GATEWAY_MSLEARN_SERVER` / `MSLEARN_ROOT` / `MSLEARN_LOCALE` | `mslearn-mcp/lib/server.js` / `mslearn-mcp/data` / `zh-cn` | 微软后端 |
| `DOCS_GATEWAY_MCWIKI_SERVER` | `mcwiki-mcp/lib/server.js` | 中文 Wiki 后端 |
| `MCWIKI_ENABLED` | 未设置（禁用） | 传给 mcwiki 后端；需为 `1` 才启用 |
| `MCWIKI_API` | 空 | 传给 mcwiki 后端；由使用者确认许可后填写 |

## 目录

```text
docs-gateway/
  package.json
  README.md
  lib/
    server.js       stdio MCP 服务器（4 个工具）
    sources.js      四个工具的 schema、帮助文本、命令解析与后端参数映射
    backends.js     五个后端子进程的路径/环境/超时配置
    mcp-client.js   最小 stdio MCP 客户端（懒启动、按行 JSON-RPC、重试）
    args.js         分词、flag 解析、类型校验
  test/
    args.test.mjs
    sources.test.mjs
    smoke.mjs
```

## 注意

- mcdk 的 `minecraft_docs` 搜索是子串模糊匹配，多词会被空格拼接；含空格的参数要加引号。
- `mcdk-assistant.exe` 会把 UTF-8 路径按 GBK 解码，所以日志里中文路径可能乱码；必须经 `bridge.py` 启动（本网关默认如此）。
- `netease_docs search` 的官方文档与开发指南是两个独立后端，结果按来源分节展示；网易 ModSDK 的 C 接口不是异常驱动，跨线程共享 VM、资源全局撞名等语义问题以官方文档为准。
- `microsoft_docs` 的目录来自 en-us `toc.json`（zh-cn 目录已陈旧），页面按 `MSLEARN_LOCALE` 抓取；未翻译页正文是英文，搜索中文关键词可能 0 命中。
- 本网关只负责文档查询；文件、命令执行等操作仍用其他工具。
