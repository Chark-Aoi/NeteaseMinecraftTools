# mcdevdocs-mcp

网易《我的世界》中国版开发者文档“开发指南”栏目的本地镜像 MCP 服务端。开源版不内置上游数据源地址，默认不自动同步；使用者需按下面的说明自行填写数据源地址，确认目标站点条款、robots.txt 与内容许可后，再手动同步。仓库不提供同步好的镜像数据。

> **免责声明**：本组件只提供本地镜像工具，不是网易、Mojang 或 Microsoft 的官方项目，与其无隶属、授权或认可关系。抓取到的正文可能受著作权保护，本地保存不等于获得许可。使用前请阅读 [DISCLAIMER.md](../DISCLAIMER.md)；请勿提交、分发镜像数据或用于公开采集服务。

## 本地镜像与数据源

- 开源版的抓取代码不含上游 URL。请在 `lib/sync.js` 中找到 `BASE` 常量，在确认目标站点允许后填入自己的数据源根地址。未填写时，`mcdevdocs_sync` / CLI `sync` 会返回“数据源地址未配置”的错误，不会发起请求。
- 默认不自动同步：启动服务以及 `search` / `open` / `read` / `find` / `list` 都只读本地缓存，不联网；只有显式调用 `mcdevdocs_sync` 或 CLI `sync` 才可能联网。
- 手动同步单次最多 50 页，并发上限 2，请求间隔约 1 秒；每个进程最多 200 次 HTTP 请求。遇到 429/5xx 会按 `Retry-After` 退避（单次最多等待 60 秒）。同步可能因页数上限需要分几次完成，结果中的 `deferred` 表示尚未处理的页数。
- 本地镜像存为 `data/pages/**/*.json` 与 `data/manifest.json`，可能包含完整正文；`data/` 已在 `.gitignore` 中排除。请勿提交、分发或用于公开镜像，任务结束后删除不再需要的副本。

## 增量机制

站点是 VitePress 静态站，根目录的 `hashmap.json`（约 72 KB、996 个键）记录页面内容 chunk 哈希；内容一变哈希就变。手动同步时先拉哈希表，和本地 `manifest.json` 比较，只抓新增或变更的页面。由于单次同步有 50 页上限，154 篇指南的全量镜像需要分多次手动同步完成。站点 `Cache-Control` 为 300 秒，`MCDEVDOCS_TTL_MS` 仅用于判断缓存年龄提示，不会触发自动联网。

## 工具

| 工具 | 作用 |
|---|---|
| `mcdevdocs_search` | 关键词搜本地指南，返回标题/路径/字符数/章节数/摘要 |
| `mcdevdocs_open` | 打开一篇，返回句柄、章节大纲（含行范围）、摘要 |
| `mcdevdocs_read` | 按句柄读正文：整页 / 章节 / 行范围 |
| `mcdevdocs_find` | 页内字面量查找，返回章节 + 行号 + 上下文 |
| `mcdevdocs_list` | 列出本地指南页面 |
| `mcdevdocs_sync` | 手动同步更新（可 `force` 忽略 ETag）；受数据源、页数、并发和请求上限约束 |
| `mcdevdocs_status` | 缓存页数、数据年龄、上次同步结果 |

## 目录

```text
lib/html.js     VitePress 页面 → 结构化 blocks
lib/render.js   blocks → Markdown 文本、章节切分
lib/page.js     行号与章节范围
lib/store.js    内存索引与搜索
lib/sync.js     hashmap 增量同步与请求护栏（`BASE` 在此填写）
lib/server.js   MCP stdio 服务端
data/pages/     本地指南 JSON（运行时生成，不随仓库提供）
data/manifest.json  哈希与元信息基线（运行时生成）
```

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `MCDEVDOCS_ROOT` | `./data` | 本地镜像目录 |
| `MCDEVDOCS_TTL_MS` | `300000` | 缓存年龄超过该值时在工具返回中提示；不会自动同步 |
| `MCDEVDOCS_HANDLES` | `24` | 句柄缓存数量 |

## 手动运行与测试

```bash
node lib/server.js          # 启动 MCP（stdio）
node lib/cli.js sync        # 先按 README 填写 `BASE`，再手动同步
node lib/cli.js status
node lib/cli.js search 自定义武器
node test/sync.test.mjs
```

## 免责声明与使用限制

- “开发指南”页面及相关资源归网易及原权利人所有；公开可访问不等于可自由复制、翻译、再分发或商业使用。复用正文以官方站点条款和页面标注为准，并保留署名与权利声明。
- 本组件可能生成完整正文的本地副本；不要提交 `data/`、批量导出或把本组件作为公开抓取服务运行。仓库 MIT 许可只覆盖自身代码。
- 本组件按“现状”提供，不保证内容准确、完整或持续可用；完整条款见 [DISCLAIMER.md](../DISCLAIMER.md)。
