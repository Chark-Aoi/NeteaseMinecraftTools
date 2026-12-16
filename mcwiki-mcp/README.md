# dsh-mcwiki-mcp

中文 Minecraft Wiki 的查询 MCP server（stdio）；依赖 `cheerio`（Node >= 20，需要 `npm install`）。**开源版默认禁用**，不内置 API 地址；使用者需先确认目标站点条款、robots.txt 与内容许可，再自行启用和填写地址。

> **免责声明**：本组件与中文 Minecraft Wiki 运营方、Mojang、Microsoft、网易无隶属或授权关系。站点 robots.txt 当前对 API 与 REST 路径有 Disallow；低频与只读不等于已获授权。详细说明见 [DISCLAIMER.md](../DISCLAIMER.md)；如无法确认允许，请不要启用。

## 启用与数据源

- 默认禁用：未设置 `MCWIKI_ENABLED=1` 时，工具调用会直接返回禁用提示，不发起请求。
- 数据源地址不在代码中。确认允许后，设置 `MCWIKI_API` 环境变量，或修改 `lib/page.js` 的 `DEFAULT_API` / `lib/server.js` 的 `API` 常量（默认均为空）。推荐用环境变量，便于本地配置不进入版本库。
- 请求护栏：全局串行、约 1 秒间隔、20 秒超时、最多 10 分钟 / 300 条响应内存缓存，每个进程最多 200 次 HTTP 请求。句柄缓存默认 32 条；进程退出即清空。
- 没有自动同步或后台刷新：只有启用后调用 `search` / `open` 才会联网，`read` / `find` 读内存内容。站点 robots.txt 对 API 与 REST 路径标注了 Disallow；本开源版也移除了 REST 抓取辅助函数。

## 三层

1. `mcwiki_search` —— 关键词查来源，回 `{title, pageid, size, sizeText, wordcount}` 和命中总数。`size` 是 wikitext 字节数，`sizeText` 是 KB/MB 约值。
2. `mcwiki_open` —— 打开条目，正文缓存在服务端内存，返回句柄、章节大纲（标题 + 行范围）、开头摘要、Infobox 键名。
3. `mcwiki_find` / `mcwiki_read` —— 条目内 Ctrl+H 字面量查找和按章节/行范围读正文；不联网。

句柄形如 `#1`，内存缓存默认 32 条，超了删最早打开的；进程退出即清空。

## 启动与测试

```bash
MCWIKI_ENABLED=1 MCWIKI_API='<确认允许后自行填写的 API 地址>' node lib/server.js
node lib/server.js export 红石比较器  # 同样需要启用并配置地址
node smoke.mjs                        # 真实网络冒烟；需启用并配置地址
node test/text.test.mjs               # 解析器单测
```

Windows 下请用 PowerShell 或命令提示符对应语法设置环境变量。网络相关命令只有在完成前置配置后才会工作。

## MCP 客户端配置（stdio，路径相对仓库根）

```json
{
  "mcpServers": {
    "mcwiki": {
      "command": "node",
      "args": ["mcwiki-mcp/lib/server.js"],
      "env": {
        "MCWIKI_ENABLED": "1",
        "MCWIKI_API": "<确认允许后自行填写的 API 地址>",
        "MCWIKI_TIMEOUT_MS": "20000",
        "MCWIKI_CACHE_ENTRIES": "32"
      }
    }
  }
}
```

## 实现要点

- `lib/api.js`：全局串行 + 1 秒间隔，20 秒超时，10 分钟 / 300 条响应内存缓存；默认禁用检查；请求计数上限。
- `lib/text.js`：HTML → 文本，处理 mcui 合成格、表格、嵌套表和章节范围。
- 本组件不内置站点 URL，不提供 REST 抓取辅助函数，也不在未启用时发起任何网络请求。
- 当前 UA 是 `mcwiki-mcp/0.3 (local documentation mirror; user-configured endpoint)`。

## 免责声明与使用限制

- 中文 Minecraft Wiki 的条目、图片、模板等内容版权归其贡献者及原权利人所有；使用或转载正文时，请遵守站点声明的许可（具体以站点版权页为准）及署名、非商业、相同方式共享等要求。
- 站点 robots.txt 当前对 API 与 REST 路径有 Disallow；请先确认许可再启用。不得用于批量抓取、全站镜像、绕过访问限制、公开对外服务或再分发正文。
- 仓库的 MIT 许可仅覆盖自身代码，不覆盖 Wiki 内容。完整条款见 [DISCLAIMER.md](../DISCLAIMER.md)。
