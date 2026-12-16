# mslearn-mcp

微软 Minecraft Creator 文档的本地镜像 MCP 服务端。开源版不内置上游数据源地址，默认不自动同步；使用者需按下面的说明自行填写数据源地址，确认目标站点条款、robots.txt 与内容许可后，再手动同步。仓库不提供同步好的镜像数据。

> **免责声明**：本组件只提供本地镜像工具，不是 Microsoft、Mojang 或 Microsoft Learn 的官方项目，与其无隶属、授权或认可关系。抓取到的正文可能受著作权保护，本地保存不等于获得许可。使用前请阅读 [DISCLAIMER.md](../DISCLAIMER.md)，自行确认目标站点条款、robots.txt、内容许可与当地法律；请勿提交、分发镜像数据或用于公开采集服务。

## 上游来源与许可

Microsoft Learn 的 Minecraft Creator 文档由微软公开文档仓库 [MicrosoftDocs/minecraft-creator](https://github.com/MicrosoftDocs/minecraft-creator) 构建，构建源目录为 `creator/`。该仓库提供两个许可文件：`LICENSE` 是文档内容的 CC BY 4.0，`LICENSE-CODE` 是示例代码/脚本的 MIT；另有 `ThirdPartyNotices.md` 记录第三方材料。复用、改编或镜像正文与代码时，请保留署名、许可声明和来源链接，并遵守第三方声明；上游许可不自动覆盖 Learn 页面上其他单独标注的内容。

当前 `mslearn-mcp` 适配的是 Learn 风格的 `toc.json` 和页面 Markdown；它不会自动克隆该 GitHub 仓库。使用者可自行选择 Learn 或该仓库中确认允许的来源，并把地址填到下面的本地配置中。

## 本地镜像与数据源

- 开源版的抓取代码不含上游 URL。请在 `lib/learn.js` 中找到 `ORIGIN` 常量，在确认目标站点允许后填入自己的数据源根地址。未填写时，同步会返回“数据源地址未配置”的错误，不会发起请求。
- 默认不自动同步：启动服务以及 `search` / `open` / `read` / `find` / `list` 都只读本地缓存，不联网；只有显式调用 `mslearn_sync` 或 CLI `sync` 才可能联网。
- 手动同步单次最多 100 页，并发上限 2，请求间隔约 1 秒；每个进程最多 200 次 HTTP 请求。遇到 429/5xx 会按 `Retry-After` 退避（单次最多等待 60 秒）。`full=true` 对全部页面做条件校验，`force=true` 强制重下；未处理完的部分会以 `deferred` 计数返回，需要再次手动同步。
- 目录使用 en-us 的 `toc.json`（约 2858 条），页面请求 Markdown + YAML front matter，用 ETag / Last-Modified 做条件校验；未变化返回 304。zh-cn 目录已陈旧，`MSLEARN_LOCALE=zh-cn` 时页面仍走 zh-cn，未翻译页回退英文。
- 本地镜像存为 `data/manifest.json` 与 `data/pages/**/*.json`，可能包含完整正文。`data/` 已在 `.gitignore` 中排除；不要提交、上传、打包分发或用于公开镜像，任务结束后请删除不再需要的副本。

## MCP 工具

| 工具 | 作用 |
| --- | --- |
| `mslearn_search` | 搜本地镜像的标题/正文，返回标题、path、字数、行数、更新时间、命中片段 |
| `mslearn_open` | 打开本地页面，返回句柄 `#N`、摘要、章节大纲（含行范围）；不联网 |
| `mslearn_read` | 按句柄读正文：section（序号/标题）或 from/to，每次最多 400 行 |
| `mslearn_find` | 页面内字面量查找（类似 Ctrl+F），返回行号/列号/章节/上下文，不联网 |
| `mslearn_list` | 列出本地页面（filter / prefix / limit） |
| `mslearn_sync` | 手动同步：需先填写 `ORIGIN`；默认只校验目录与新增页，`full=true` 条件校验全部，`force=true` 强制重下 |
| `mslearn_status` | 本地镜像状态：页数、缺失数、同步时间、目录 ETag、句柄数 |

句柄最多保留 24 个（`MSLEARN_HANDLES` 可调），超了最早的失效。

## 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `MSLEARN_ROOT` | `<项目>/data` | 本地镜像目录 |
| `MSLEARN_LOCALE` | `zh-cn` | 页面语言：`zh-cn` 或 `en-us`（目录始终用 en-us） |
| `MSLEARN_HANDLES` | `24` | 同时保留的页面句柄数 |

## 命令行

```bash
node lib/cli.js sync [--full] [--force] [--concurrency 1..2]
node lib/cli.js status
node lib/cli.js search <关键词> [--limit N]
node lib/cli.js list [过滤词] [--limit N]
node lib/cli.js export <页面路径> [-o 文件]
```

CLI 同步同样执行上面的页数、并发和进程请求上限；不会因为直接运行 CLI 而绕过。

## 目录结构

- `lib/learn.js`：数据源配置（`ORIGIN`）、请求限速与预算、toc 解析、条件请求、fetchToc/fetchPage
- `lib/doc.js`：Markdown → 行/标题/章节/摘要
- `lib/sync.js`：目录同步、全量条件校验、单页刷新、manifest 与页面文件读写
- `lib/store.js`：本地索引（DocStore）：加载、搜索、路径匹配、列表
- `lib/server.js`：MCP stdio 服务端（7 个工具；不自动同步）
- `lib/cli.js`：手动同步/查询/导出
- `data/manifest.json` 与 `data/pages/**/*.json`：运行时生成的本地镜像（不随仓库提供）

## 测试

```bash
node --test test/doc.test.mjs
```

## 免责声明与使用限制

- Microsoft Learn 的 Minecraft Creator 文档及相关内容归 Microsoft 及其许可方所有；公开可访问不等于无限制使用。其上游公开仓库为 [MicrosoftDocs/minecraft-creator](https://github.com/MicrosoftDocs/minecraft-creator)：文档内容见 `LICENSE`（CC BY 4.0），示例代码/脚本见 `LICENSE-CODE`（MIT）。复用或镜像时请保留署名、许可与来源链接，并遵守 `ThirdPartyNotices.md`；上游许可不自动覆盖 Learn 页面上其他单独标注的内容。
- 本组件的本地镜像可能包含完整正文；`data/` 不随仓库提供且已被排除。不要提交、批量导出或把本组件作为公开抓取服务运行。
- 仓库的 MIT 许可仅覆盖自身代码，不覆盖第三方正文、接口或商标。完整条款、使用限制与责任说明见 [DISCLAIMER.md](../DISCLAIMER.md)。
