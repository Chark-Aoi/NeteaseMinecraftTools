# mcdk-cn-bridge

mcdk-assistant 的中文路径桥接层。

## 为什么需要

`mcdk-assistant.exe` 把 JSON 里收到的 UTF-8 路径字节按 GBK 解码。路径里只要有非 ASCII 字符：

- 读：解码后指向不存在的文件 → `无法打开文件: ...`
- 写：文件被写成乱码名 → 传 `中文out.png`，实际落盘 `涓枃out.png`

受影响的工具：`minecraft_ui`、`minecraft_model`、`minecraft_animation`、`minecraft_nbt`、`minecraft_pixelart`、`minecraft_docs` 的 read。

## 它做什么

一个 stdio MCP 代理，夹在客户端和真正的 exe 之间：

1. 拦下 `tools/call` 里 `command` 参数中的绝对路径
2. 含非 ASCII 的路径换成 `cache/` 下的纯 ASCII 替身
3. 读：先把原文件拷进 `cache/`
4. 写：调用结束后把 `cache` 里变动的文件拷回原位置
5. 返回文本里的 `cache` 路径换回原路径

纯 ASCII 路径原样透传，不产生任何拷贝。

## 用法

MCP 客户端里把 `mcdk` 连接器改成（路径相对仓库根；客户端要求绝对路径时按实际位置补全）：

```json
{
  "name": "mcdk",
  "serverName": "mcdk",
  "transport": "stdio",
  "command": "python",
  "args": ["mcdk-cn-bridge/bridge.py"],
  "env": {
    "MCDK_ASSISTANT_EXE": "mcdk-assistant/mcdk-assistant.exe"
  },
  "cwd": "."
}
```

也可以手动跑：

```bash
python bridge.py            # 从 stdin 读 JSON-RPC，往 stdout 写
```

## 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `MCDK_ASSISTANT_EXE` | `../mcdk-assistant/mcdk-assistant.exe` | 真正的 exe（相对 `bridge.py` 所在目录） |
| `MCDK_BRIDGE_CACHE` | `./cache` | 缓存目录 |
| `MCDK_BRIDGE_LOG` | 空 | 调试日志路径，不设则不写 |

## 验证过什么

`test_bridge.py` 和 `test_other_tools.py` 真的 spawn 一个 `mcdk-assistant.exe` 走完整 stdio 链路：

| 场景 | 结果 |
| --- | --- |
| `minecraft_ui` tree 读中文目录的 json | PASS |
| `minecraft_ui` patch 改属性并写回中文路径 | PASS（alpha 0.5 → 0.9 落盘确认）|
| `minecraft_pixelart` save 到中文目录 | PASS |
| `minecraft_pixelart` save 中文文件名 | PASS |
| `minecraft_pixelart` load 中文路径 | PASS |
| `minecraft_model` parse 中文路径 | PASS |
| `minecraft_animation` parse 中文路径 | PASS |
| `minecraft_nbt` view 中文路径 | PASS |
| `minecraft_docs` read 中文路径 | PASS |
| 纯 ASCII 路径透传 | PASS（不产生拷贝）|

跑测试：

```bash
python test_bridge.py
python test_other_tools.py
```

## 局限

- 只处理 `command` 里的绝对路径。走 `--content` 的内容不受影响，也不需要处理。
- 缓存文件不自动清理，改完后可手动删 `cache/`。
- 桥接层不理解各工具语义，只做路径搬运；读文件时原文件必须已存在，否则按写处理。
