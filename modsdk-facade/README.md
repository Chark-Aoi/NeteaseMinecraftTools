# modsdk-facade

把本地 modsdk-mcp-server 的 **39 个工具**收敛成 **2 个能力族入口**，沿用 MCDK 的 `command` 子命令风格。

## 为什么

modsdk 那 39 个工具是 `injectionMode: always` 全量注入，十几个 `generate_*` 长期占据工具列表。
facade 不改动原仓库，只是薄薄包一层：`from modsdk_mcp.server import call_tool`，转发参数，返回原文。

## 用法

路径相对仓库根；`MODSDK_REPO` 不设时按 `facade.py` 的相对位置找 `modsdk_mcp_server/`，客户端要求绝对路径时自行补全。

```json
{
  "mcpServers": {
    "modsdk-facade": {
      "command": "python",
      "args": ["modsdk-facade/facade.py"]
    }
  }
}
```

## minecraft_docs

| 子命令 | 转发到 |
|---|---|
| `api <关键词> [--type api\|event\|all] [--limit N]` | search_api |
| `detail <API名>` | get_api_detail |
| `docs <关键词> [--limit N]` | search_docs |
| `doc <相对路径>` / `section --file F --section S` | get_document / get_document_section |
| `list` / `tree <路径>` | list_documents / get_document_structure |
| `category [分类] [--type ...]` | browse_api_category |
| `component <词>` / `component-detail <id>` / `components [type]` | search_components / get_component_details / list_components |
| `practice [分类]` / `pattern <名>` | get_best_practices / get_architecture_pattern |
| `version [--section ...] [--op ...] [--query Q] [--limit N]` | get_version_changes |
| `guidance --goal G [--domain D] [--side ...] [--version V]` | get_development_guidance（max_rules 夹在 1–12） |
| `review --file <路径> [--side ...] [--type ...]` | review_code（读文件内容再传） |
| `reload` | reload_documents |

## minecraft_gen

`project` / `system` / `listener` / `command` / `item` / `block` / `item-json` / `block-json` /
`recipe` / `entity` / `loot` / `spawn-rules` / `sword` / `pickaxe` / `axe` / `shovel` / `hoe` /
`food` / `armor` / `bow` / `throwable`

参数用 `--key value` 形式，`--` 转成 `_`（`--mod-name` → `mod_name`）。`system` 带 `--side client` 时自动走客户端生成器。

## 已知取舍

- 参数校验交给下游，facade 只做名字映射；下游返回的 blocked 报告原样透出
- `review` 要读本地文件，路径必须是 facade 进程可读的绝对路径
- 没做的：`api-index://full` 之类的 Resource（39 个工具里 Resource 部分未转发）
## 实测（2026-12-03，MCP stdio 客户端逐条打）

| 命令 | 结果 |
|---|---|
| `help` / 空命令 | 返回用法表（807 字） |
| `api PlaySound` | 5 条命中，含客户端/服务端标注与参数 |
| `detail PlayCustomUIMusic` | 签名、类路径、参数表、示例 |
| `docs 材质` | 10 篇文档，带匹配章节 |
| `component minecraft:max_stack_size` | 组件定义 |
| `practice` | 全量最佳实践，12357 字（偏重，建议带分类） |
| `pattern` | 架构模式清单 |
| `version --section overview` | 3.9→3.10 差异 JSON |
| `guidance --goal 自定义物品 --side server --domain api_event` | 10703 字指导包 |
| `review --file <py>` | `{"status":"ok","issue_count":0}` |
| `doc 接口\\模型.md` | 46603 字符的文档自动降级为目录树 |
| `tree 事件\\UI.md` | 章节层级 |
| `section --file 接口\\模型.md --section CreateFreeModel` | 单节内容 |
| `category 音效` | 11 个 API/事件 |
| `project` / `system --side server|client` / `recipe` / `entity` / `item` / `block` / `listener` | 均返回可粘贴的脚手架 |
| 未知子命令 / 未知生成器 | 回落到用法表并提示 |

### 两个实测坑

1. **文档路径用反斜杠**：`doc 接口\\模型.md` 可以，`doc 接口/模型.md` 返回「文档不存在」。下游用的是 Windows 风格路径。
2. **`listener` 会拒绝不存在的事件名**：`ServerPlayerJoinEvent` 返回 `OFFICIAL_EVENT_NOT_FOUND`（blocked），因为工具「已拒绝猜测参数」。真名是 `ServerPlayerTryDestroyBlockEvent` 这类，先用 `api <关键词> --type event` 查准再生成。
3. `practice` 不带参数会把 12KB 全量规则一次吐出，带分类更省。
