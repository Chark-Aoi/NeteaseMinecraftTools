"""modsdk-facade: 把 39 个 modsdk 工具收敛成 2 个能力族入口（stdio MCP）。"""
import asyncio, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("MODSDK_REPO") or os.path.join(os.path.dirname(HERE), "modsdk_mcp_server")
sys.path.insert(0, REPO)

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool
from modsdk_mcp.server import call_tool as _call

server = Server("modsdk-facade")

DOC_HELP = """minecraft_docs —— ModSDK 文档检索
  api <关键词> [--type api|event|all] [--limit N]   精确搜 API/事件
  detail <API名>                                    取签名、参数、备注、示例
  docs <关键词> [--limit N]                         全文搜文档（备注/示例/枚举）
  doc <相对路径> [--section 标题]                    读整篇或某节
  list | tree <路径>                                列文档 / 看结构
  category [分类] [--type api|event]                按分类浏览 API
  component <关键词> | component-detail <id> | components [item|block|entity]
  practice [分类] | pattern <模式名>                最佳实践 / 架构模式
  version [--section overview|api|event|enum|documents|release_notes]
          [--op added|removed|changed] [--query Q] [--limit N]
  guidance --goal G [--domain D] [--side client|server] [--version V]
  review --file <路径> [--side ...] [--type python|json|json_ui] [--version V]
"""

GEN_HELP = """minecraft_gen —— 代码与 JSON 脚手架生成
  project --mod-name N --mod-id I [--author A] [--version V]
  system --mod-name N --class-name C [--side server|client]
  listener --event-name E [--desc D] [--side ...] [--kind ...]
  command --command-name C
  item --item-id ID [--namespace NS] [--display D] [--max-stack N]
  block --block-id ID [--namespace NS] [--destroy-time T] [--resistance R]
  其余：item-json block-json recipe entity loot spawn-rules
        sword pickaxe axe shovel hoe food armor bow throwable
        用法 gen <子命令> --help 或直接给 --namespace/--item-id 等参数
"""

def _argv(command):
    return command.strip().split()

def _flags(argv):
    out, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            k = a[2:].replace("-", "_")
            v = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("--") else True
            out[k] = v
            i += 2 if v is not True else 1
        else:
            i += 1
    return out

DOC_ROUTES = {
    "api": ("search_api", lambda f: {"query": f.get("q", ""), "entry_type": f.get("type", "all"), "limit": int(f.get("limit", 5))}),
    "detail": ("get_api_detail", lambda f: {"name": f.get("q", "")}),
    "docs": ("search_docs", lambda f: {"query": f.get("q", ""), "limit": int(f.get("limit", 10))}),
    "doc": ("get_document", lambda f: {"filepath": f.get("q", "")}),
    "list": ("list_documents", lambda f: {}),
    "category": ("browse_api_category", lambda f: {"category": f.get("q") or None, "entry_type": f.get("type") or "all"}),
    "component": ("search_components", lambda f: {"query": f.get("q", ""), "component_type": f.get("type") or "all"}),
    "component-detail": ("get_component_details", lambda f: {"component_id": f.get("q", "")}),
    "components": ("list_components", lambda f: {"component_type": f.get("type") or "all"}),
    "practice": ("get_best_practices", lambda f: {"category": f.get("q") or "all"}),
    "pattern": ("get_architecture_pattern", lambda f: {"pattern_name": f.get("q", "")}),
}

GEN_ROUTES = {
    "project": "generate_mod_project", "system": "generate_server_system",
    "listener": "generate_event_listener", "command": "generate_custom_command",
    "item": "generate_custom_item", "block": "generate_custom_block",
    "item-json": "generate_item_json", "block-json": "generate_block_json",
    "recipe": "generate_recipe_json", "entity": "generate_entity_json",
    "loot": "generate_loot_table_json", "spawn-rules": "generate_spawn_rules_json",
    "sword": "generate_sword_json", "pickaxe": "generate_pickaxe_json",
    "axe": "generate_axe_json", "shovel": "generate_shovel_json",
    "hoe": "generate_hoe_json", "food": "generate_food_json",
    "armor": "generate_armor_json", "bow": "generate_bow_json",
    "throwable": "generate_throwable_json",
}

async def dispatch(name, command):
    argv = _argv(command)
    if not argv:
        return DOC_HELP if name == "minecraft_docs" else GEN_HELP
    head, rest = argv[0], argv[1:]
    flags = _flags(rest)
    positional = [a for a in rest if not a.startswith("--")]

    if name == "minecraft_docs":
        if head in ("help",):
            return DOC_HELP
        if head in DOC_ROUTES:
            tool, build = DOC_ROUTES[head]
            args = build({"q": positional[0] if positional else "", **flags})
            return (await _call(tool, args))[0].text
        if head == "tree":
            return (await _call("get_document_structure", {"filepath": flags.get("q", positional[0] if positional else "")}))[0].text
        if head == "section":
            return (await _call("get_document_section", {"filepath": flags.get("file", ""), "section_title": flags.get("section", "")}))[0].text
        if head == "version":
            args = {"section": flags.get("section", "overview"), "operation": flags.get("op", "all"),
                    "query": flags.get("query", ""), "limit": int(flags.get("limit", 20))}
            return (await _call("get_version_changes", args))[0].text
        if head == "guidance":
            try:
                max_rules = int(flags.get("max_rules", 12))
            except (TypeError, ValueError):
                max_rules = 12
            max_rules = max(1, min(12, max_rules))
            args = {"goal": flags.get("goal", ""), "domain": flags.get("domain", "auto"), "side": flags.get("side", "auto"),
                    "target_version": flags.get("version", "current"), "max_rules": max_rules}
            return (await _call("get_development_guidance", args))[0].text
        if head == "review":
            path = flags.get("file", positional[0] if positional else "")
            with open(path, "r", encoding="utf-8") as fh:
                src = fh.read()
            args = {"code": src, "filename": os.path.basename(path), "artifact_type": flags.get("type", "auto"),
                    "side": flags.get("side", "auto"), "target_version": flags.get("version", "current")}
            return (await _call("review_code", args))[0].text
        if head == "reload":
            return (await _call("reload_documents", {}))[0].text
        return "未知子命令：%s\n\n%s" % (head, DOC_HELP)

    if head == "help":
        return GEN_HELP
    tool = GEN_ROUTES.get(head)
    if not tool:
        return "未知生成器：%s\n\n%s" % (head, GEN_HELP)
    args = {k: v for k, v in flags.items()}
    if head == "system" and flags.get("side") == "client":
        tool = "generate_client_system"
    if positional:
        for key in ("mod_name", "class_name", "event_name", "command_name", "item_id", "block_id",
                    "recipe_type", "recipe_id", "entity_id", "namespace", "mod_id", "pattern_name"):
            if key not in args:
                args[key] = positional[0]
                break
    return (await _call(tool, args))[0].text

@server.list_tools()
async def list_tools():
    return [
        Tool(name="minecraft_docs", description="ModSDK 文档检索：API/事件、签名、教程、组件、版本差异、开发指导、代码审查。用 command 传子命令，先发 'help'。",
             inputSchema={"type": "object", "properties": {"command": {"type": "string", "description": "如 'api SpawnItemToPlayerInv'、'detail GetBlockInfo'、'help'"}}, "required": ["command"]}),
        Tool(name="minecraft_gen", description="生成 ModSDK 代码与 JSON 脚手架：项目、System、监听、物品、方块、配方、实体等。用 command 传子命令，先发 'help'。",
             inputSchema={"type": "object", "properties": {"command": {"type": "string", "description": "如 'item --item-id ruby --namespace myns'、'help'"}}, "required": ["command"]}),
    ]

@server.call_tool()
async def call_tool(name, arguments):
    command = str(arguments.get("command", "")).strip()
    if name not in ("minecraft_docs", "minecraft_gen"):
        return [TextContent(type="text", text="未知工具：%s" % name)]
    try:
        text = await dispatch(name, command)
    except Exception as exc:
        text = "执行失败：%s: %s" % (type(exc).__name__, exc)
    return [TextContent(type="text", text=text)]

async def main():
    async with stdio_server() as (r, w):
        await server.run(r, w, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
