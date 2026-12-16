# 补全库与官方文档的一致性核对

> **来源与口径**
>
> - 比对对象：社区补全库 `mc-netease-sdk-nyrev` 3.10.0.81447 与 `modsdk_mcp_server/docs/` 下的 `interface.json`（1702 个 API）、`events.json`（304 条事件）。
> - 生成脚本：[inventory.py](inventory.py)。
> - 本文只做**差异摘要**：记录补全库相对官方文档的修正与缺陷条目，不重新分发 SDK 源码，不导出完整接口表。
> - `modsdk_mcp_server/` 不随本仓库分发；两个补全库随仓库保留在 `.venv/` 与 `.venv27/` 的 `Lib/site-packages/` 下。

---

# 网易 ModSDK 官方文档比对报告

比对日期：2026-12-16

- 官方文档基线：`modsdk_mcp_server/docs/` 与 `modsdk_mcp_server/input/`（ModSDK 3.10；接口条目标注 `sdk_version=3.10`，文档 `source_last_modified=2026-10-28`）
- 官方补全库：`mc-netease-sdk` 3.10.0.81573，位于 `.venv27/Lib/site-packages/`（Python 2.7.18）
- 社区补全库：`mc-netease-sdk-nyrev` 3.10.0.81447，位于 `.venv/Lib/site-packages/`（Python 3.12.9）
- 文档索引：`docs/interface.json` 共 152 个类路径键、1702 个 API；`docs/events.json` 共 304 个事件（apollo 2、client 122、server 180）

## 摘要

1. **接口覆盖完整**：1702 个 API 在 nyrev 中全部能按类路径直接定位；参数名/数量有 1701 个与文档参数表一致。唯一不一致是 `PhysxComponentServer.SetActorFlag`：文档参数表列 `[flag]`，nyrev 为 `[flag, val]`，而官方文档示例本身用的是两参调用（`comp.SetActorFlag(PxActorFlag.eDISABLE_GRAVITY, True)`）。
2. **nyrev 修正了 4 处官方补全库与文档不一致的地方**：`Quaternion.Euler`、`SetActorFlag` 的第二参、`GetUIScreenProxyCls()` 返回类型、`NativeScreenManager.instance()` 的调用链。
3. **nyrev 仍有明确的类型注释退化**：`GetToggleOption` 的参数类型使用未定义的 `__OptionId`；`EffectComponentClient/Server.GetAllEffects` 的返回类型丢掉了文档中的 `None`；`ScreenNode` 的 5 个生命周期方法丢掉了 `() -> None` 类型注释。
4. **类型注释整体更具体**，但这带来了大量和文档的“字面差异”。1702 个 API、2465 个文档参数类型、1545 个非空返回类型中，nyrev 参数类型不一致 273 个、返回类型不一致 133 个；官方包在这两项上分别是 0 和 1 个（那 1 个只是 `dict/None` 的写法差异）。详细分类见第 2 节。
5. **新增模块与成员有一部分没有本地官方文档依据**：`miniMapBaseScreen.py`、`richText.py` 补上了文档中提到的类，但它们的完整方法表在本地快照里并不单独存在；`Quaternion` 新增的若干成员、`BaseUIControl.FullPath/GetLayer`、`BaseSystem.Update/Destroy`、`NativeScreenRegisterData/GetCustomData`、`RichTextItem.clearRichText` 均在本地 docs/input 中检索不到。
6. **事件没有符号化**：304 个事件名在两份补全库的类/函数/变量声明中均命中 0；事件参数仍需查文档，补全库只提供 API 侧的类型。

## 1. API 对齐与签名

### 1.1 总表

| 比对项 | 官方包 | nyrev |
| --- | ---: | ---: |
| API 索引内可定位 | 1702 / 1702 | 1702 / 1702 |
| 参数名/数量与文档一致 | 1702 / 1702 | 1701 / 1702 |
| 有参数类型注释 | 2465 / 2465 | 2465 / 2465 |
| 参数类型与文档一致（归一化后） | 2465 / 2465 | 2192 / 2465 |
| 有返回类型注释的非空返回 | 1545 / 1545 | 1412 / 1545 |
| API 函数带类型注释 | 1702 / 1702 | 1697 / 1702 |

### 1.2 参数名/数量

nyrev 唯一不一致：

- 接口：`server.component.physxCompServer.PhysxComponentServer.SetActorFlag`
- 文档参数表：`flag:int`（`modsdk_mcp_server/docs/interface.json:56525-56553`，同页示例却调用 `SetActorFlag(PxActorFlag.eDISABLE_GRAVITY, True)`）
- 官方包：`.venv27/Lib/site-packages/mod/server/component/physxCompServer.py:121` `def SetActorFlag(self, flag):`
- nyrev：`.venv/Lib/site-packages/mod/server/component/physxCompServer.py:123` `def SetActorFlag(self, flag, val):`
- 判断：nyrev 跟文档示例一致；是文档参数表自身漏了 `val`，不是 nyrev 多造参数。

## 2. 类型注释与文档类型对比

`docs/interface.json` 共 2465 个参数类型、1545 个非空返回类型。按类型字符串归一化后得到：

- 官方包：返回 1544/1545 一致，唯一差异是 `LobbyGameCompServer.GetRoomInfo` 文档 `dict/None`、SDK `Union[dict,None]`，实际上等价；参数 2465/2465 一致（官方把 `minecraftEnum` 等枚举名也照抄进了类型注释）。
- nyrev：返回 1412/1545 一致（133 个不一致），参数 2192/2465 一致（273 个不一致）。
- nyrev 有 5 个 API 函数完全没有类型注释，正好是 `ScreenNode.Update`、`Destroy`、`Create`、`OnDeactive`、`OnActive`；官方包对应位置均为 `# type: () -> 'None'`（`.venv27/Lib/site-packages/mod/client/ui/screenNode.py:16-45`；nyrev 在 `.venv/Lib/site-packages/mod/client/ui/screenNode.py:82-110`）。

### 2.1 差异特征

以下按 406 个不一致逐项统计，特征可重叠：

| 特征 | 数量 | 说明 |
| --- | ---: | --- |
| SDK 使用参数化泛型，文档用裸类型 | 253 | `list(dict)` → `List[Dict[...]]`、`dict` → `Dict[str, ...]`、`tuple` → `Tuple[float,float,float]`、`function` → `Callable[[dict], Any]` |
| SDK 用 `Literal[...]` 列枚举值 | 115 | 如 `TimeEaseType` → `Literal["linear", ...] | str`、`ShapeType` → `Literal[1,2,3,4,5,6] | int`、`WalkState` → `Literal[1,2,3] | int` |
| SDK 在返回类型上补了 `| None` | 186 | 文档常写“失败/无结果返回 None”，但类型表未写；SDK 把它补进类型注解 |
| 文档写“或 None”，SDK 漏掉 None | 2 | 仅 `EffectComponentClient.GetAllEffects` 与 `EffectComponentServer.GetAllEffects` |
| 文档与 SDK 的 base type 不相交 | 14 | 多数是枚举别名/字面量写法；需人工判断的见 2.2 |

这些差异多数不是错误：nyrev 把官方原先“文档原样照抄”的宽类型改成了更具体的类型，对补全更有利；但类型更具体也意味着与文档的逐字一致性变差。

### 2.2 需要人工判断的候选

| 接口 | 文档 | 官方包 | nyrev | 判断 |
| --- | --- | --- | --- | --- |
| `Quaternion.Euler` | 参数 `x,y,z`，示例 `Euler(30,15,45)`（`input/10-基本概念/11-Quaternion.md:111-136`） | `Euler(roll=0.0, pitch=0.0, yaw=0.0)`（`.venv27/Lib/site-packages/mod/common/utils/mcmath.py:112`） | `Euler(x=0.0, y=0.0, z=0.0)`（`.venv/Lib/site-packages/mod/common/utils/mcmath.py:305`） | **nyrev 符合教程**；官方包用 roll/pitch/yaw 会破坏按文档关键字调用的代码 |
| `GetUIScreenProxyCls()` | 返回表写 `type(CustomUIControlProxy)`，示例却把返回值当 `CustomUIScreenProxy`（`docs/接口/自定义UI/通用.md:428,434`） | `Type[CustomUIControlProxy]`（`.venv27/Lib/site-packages/mod/client/extraClientApi.py:344-345`） | `Type[CustomUIScreenProxy]`（`.venv/Lib/site-packages/mod/client/extraClientApi.py:343-344`） | **文档/官方包疑为复制错误**，nyrev 修正，与示例一致 |
| `GetNativeScreenManagerCls()` / `NativeScreenManager.instance()` | 返回 `type(NativeScreenManager)`；示例调用 `NativeScreenManager.instance().RegisterScreenProxy(...)`（`docs/接口/自定义UI/通用.md:229-253`，`input/21-界面与交互/61-原生界面修改文档.md:72-81`） | 返回 `Type[NativeScreenManager]`，但类里没有 `instance` | 模块级 `def instance()`；`extraClientApi.py:326-334` 定义 `class __NativeScreenManagerModule: instance = NativeScreenManager.instance`，并让 `GetNativeScreenManagerCls()` 返回该包装类型 | **nyrev 让文档示例的类型链走通**；不是把 instance 直接加进类，而是通过返回类型包装实现 |
| `GetToggleOption(optionId)` | 参数 `optionId: str`，返回 `int`（`docs/接口/游戏设置.md:156-176`） | `(str) -> 'int'`（`.venv27/Lib/site-packages/mod/client/component/playerViewCompClient.py:55-56`） | 参数 `__OptionId`，返回 `int`（`.venv/Lib/site-packages/mod/client/component/playerViewCompClient.py:58-59`） | **nyrev 缺陷**：`__OptionId` 在整个包中没有定义（也没有 import）；应使用 `OptionId` 或文档的 `str` |
| `EffectComponentClient.GetAllEffects()` / `EffectComponentServer.GetAllEffects()` | 返回 `list(dict)或None`，说明写“无状态效果时返回 None”（`docs/接口/实体/状态效果.md:63`、`:101`） | `Union[List[dict], None]`（`.venv27/.../effectCompClient.py:8-9`，`.venv27/.../effectCompServer.py:22-23`） | `List[Dict[str, str | int | float]]`（`.venv/Lib/.../effectCompClient.py:9-10`，`.venv/Lib/.../effectCompServer.py:23-24`） | **nyrev 回归**：漏了 `None`，调用方做空值检查时类型提示会不准确 |
| `getEntitiesOrBlockFromRay(..., filterType=1)` | `filterType: minecraftEnum`；返回 `list(dict)`，备注“没有选中目标时返回 None”（`docs/接口/世界/实体管理.md:970-1019`） | `filterType: minecraftEnum`，返回 `List[dict]`（`.venv27/.../extraClientApi.py:820-821`） | `filterType: int`，返回 `List[Dict[str, str | tuple]]`（`.venv/Lib/.../extraClientApi.py:818-819`） | **nyrev 弱化了参数类型**（int 比枚举宽，不算错但不如文档明确）；两个包都未在返回类型中写 `None`，与文档备注不一致 |
| `BaseUIControl.GetPropertyBag()` | 返回 `str`（`docs/接口/自定义UI/UI控件.md:1267-1271`） | `'str'`（`.venv27/.../baseUIControl.py:401-402`） | `Dict[str, Any]`（`.venv/Lib/.../baseUIControl.py:416-417`） | **文档自相矛盾**：同文件 `SetPropertyBag` 的参数是 `dict` 且描述“用字典中的每个值覆盖 PropertyBag”（`UI控件.md:4027` 起）；nyrev 的 `dict` 更合理，但不能由本地文档确认运行时返回值 |
| `ScreenNode.GetRichTextItem(path)` | 返回 `object`，描述 `RichTextItem`（`docs/接口/自定义UI/UI界面.md:501-528`） | 官方包里为 `object` 或同类宽类型 | `RichTextItem`（nyrev） | **nyrev 更具体**，可用于补全，合理 |
| `GetWalkState()` / `DrawingShapeCompClient.GetType()` | `WalkState` / `ShapeType` 枚举 | 与文档相同（枚举名） | `Literal[...] | int`（枚举值联合） | 语义基本等价，属于“更具体的字面量写法” |

## 3. 本次确认的 nyrev 修正

1. `Quaternion.Euler(x, y, z)`：官方包与教程参数名不一致，nyrev 改成文档写法。
2. `PhysxComponentServer.SetActorFlag(flag, val)`：官方包与文档参数表都少 `val`，但示例有两参；nyrev 与示例一致。
3. `GetUIScreenProxyCls()` 返回 `Type[CustomUIScreenProxy]`：修复文档/官方包里的 `CustomUIControlProxy` 复制错误。
4. `NativeScreenManager.instance()`：通过 `__NativeScreenManagerModule` 包装暴露 `instance`，让文档推荐的 `NativeScreenManager.instance().RegisterScreenProxy(...)` 在补全链中可用。

## 4. 新增模块与未文档化成员

### 4.1 新模块

- `mod/client/ui/miniMapBaseScreen.py`（nyrev `.venv/Lib/site-packages/mod/client/ui/miniMapBaseScreen.py:8-84`）：`class MiniMapBaseScreen(ScreenNode)`，补了 `__init__(namespace, name, param)` 与 12 个标记/缩放/高度方法。这些方法在 `docs/接口/自定义UI/UI控件.md` 中实际列在 `MiniMapUIControl` 名下（如 `AddEntityMarker` 在 9-33 行、`ZoomIn` 在 4959-4988 行），本地没有为 `MiniMapBaseScreen` 单独列方法表；`input/21-界面与交互/40-UIAPI文档.md:47-57` 只说明它继承 `ScreenNode` 并提示重写 `Create/Destroy` 时先调用基类。
- `mod/client/ui/richText.py`（nyrev `.venv/Lib/site-packages/mod/client/ui/richText.py:9-60`）：`class RichTextItem`。`input/21-界面与交互/30-UI说明文档.md:2951-2986` 列出 4 个方法：`registerLinkItemClickCallback`、`registerButtonItemClickCallback`、`registerRichTextFinishCallback`、`readRichText`，nyrev 与这 4 个方法一致；`clearRichText` 在本地 docs/input 检索不到。
- 这两个模块对应 `GetMiniMapScreenNodeCls()`、`GetRichTextItem()` 两个文档接口的返回类（`docs/接口/自定义UI/通用.md:201-225`、`docs/接口/自定义UI/UI界面.md:501-528`），补全方向正确。

### 4.2 未在本地官方文档中找到依据的成员

| 位置 | 成员 | 文档检索结果 |
| --- | --- | --- |
| `.venv/Lib/site-packages/mod/common/utils/mcmath.py` | `Quaternion.RotationTo`、`LookDirection`、`roll/pitch/yaw`、`HasRotation`、`wxyz`、`EulerAnglesZYX`（以及 `x/y/z/w` 只读属性） | 前 6 个在 docs/input 均 0 命中；教程未列这些成员，只说明四元数分量一般不要直接修改（`input/10-基本概念/11-Quaternion.md:263-270`） |
| `.venv/Lib/site-packages/mod/client/ui/controls/baseUIControl.py:430-436` | `FullPath() -> str`、`GetLayer() -> int` | docs/input 0 命中 |
| `.venv/Lib/site-packages/mod/common/system/baseSystem.py:16-20` | `Update()`、`Destroy()` | API 索引和 `docs/接口/通用/事件.md` 未给这两个方法建立条目；事件文档只列了 `BroadcastEvent`、`CreateEventData`、`ListenForEvent`、`UnListenAllEvents`、`UnListenForEvent` |
| `.venv/Lib/site-packages/mod/client/ui/CustomUIControlProxy.py:7-14,30-36` | `NativeScreenRegisterData`、`GetCustomData()` | docs/input 无命中；官方包没有这两项（官方类只有 `CustomUIControlProxy` 本身及其原方法） |
| `.venv/Lib/site-packages/mod/client/ui/richText.py:38-40` | `clearRichText()` | docs/input 无命中 |
| 两个包均有 | `NativeScreenManager.RegisterCustomControl`、`UnRegisterCustomControl` | docs/input 无命中；不是 nyrev 新增，但官方也缺文档 |
| 两个包均有 | `Matrix.SetListData`、`QuaternionToMatrix`、`DecomposeByQuaternion` | 教程 `12-Matrix.md` 的方法清单未列；不是 nyrev 新增 |

此外，nyrev 删除了官方包的 51 个模块（`MC` 4、`Meta` 5、`Preset` 42）和 `ModPC` 等非 SDK 内容；1702 个文档 API 没有任何一个需要这些被删模块，因此从文档 API 覆盖角度不构成缺失，但作为补全包，依赖这些模块的旧代码会失去补全。

### 4.3 类继承差异

- `CustomUIScreenProxy`：官方包 `.venv27/Lib/site-packages/mod/client/ui/CustomUIScreenProxy.py:2` 为 `class CustomUIScreenProxy(ScreenBase):`；nyrev `.venv/Lib/site-packages/mod/client/ui/CustomUIScreenProxy.py:7` 为 `class CustomUIScreenProxy(object):`。
- 官方包里的 `ScreenBase` 在整个包中找不到定义；nyrev 改成 `object` 消除了未定义基类。
- 文档 `input/21-界面与交互/61-原生界面修改文档.md:103-107` 只说它是原生界面代理类、支持 `@ViewBinder.binding`，没有写 Python 基类名。因此**不能仅凭文档判定哪种继承正确**：若运行时 `ScreenBase` 真有额外成员，nyrev 改成 `object` 会丢失这些补全；若 `ScreenBase` 只是官方包的遗留错误，nyrev 的修改就是修复。
- `NativeScreenManager` 在 nyrev 中同类对比仍为 `object`，继承未变。

## 5. 官方文档自身的不一致与缺口

1. `Quaternion.Euler`：教程参数名 `x/y/z`，官方补全库却是 `roll/pitch/yaw`。
2. `SetActorFlag`：参数表只有 `flag`，示例传两个参数。
3. `GetUIScreenProxyCls`：返回表写 `type(CustomUIControlProxy)`，示例和实际用途都是 `CustomUIScreenProxy`。
4. `GetPropertyBag` 返回写 `str`，同页 `SetPropertyBag` 参数写 `dict`，描述也明确说“字典”。
5. `GetMiniMapScreenNodeCls` 返回 `MiniMapBaseScreen`，但本地 API 索引没有这个类的条目；`UI控件.md` 里的是 `MiniMapUIControl` 的方法，`MiniMapBaseScreen` 的独立方法表在本地快照中缺失（`input/21-界面与交互/40-UIAPI文档.md:47-57` 只给了外部链接）。
6. `GetRichTextItem` 的返回类型表写 `object`，说明才写 `RichTextItem`；`RichTextItem` 本身也不在 API 索引里。
7. `getEntitiesOrBlockFromRay` 备注明确“没有选中目标时返回 None”，但接口返回类型表只写 `list(dict)`。
8. `CustomUIScreenProxy` 文档不写基类，`ScreenBase` 在补全包中又未定义。

## 6. 事件覆盖

- `docs/events.json`：apollo 2、`client.clientEvent` 122、`server.serverEvent` 180，合计 304 个事件；字段结构与 API 相同（name、param、return、state、side 等）。
- 304 个事件名在两份补全库的解析声明（类、函数、带类型变量）中均为 0 命中。补全库目前只完成接口/类/类型层面，事件监听仍应直接查事件文档。

## 7. 比对产物与复现说明

- `_stage/completion-diff/docs-analysis.json`：API/事件索引与两包的对齐统计、参数名差异、额外 SDK 方法清单。
- `_stage/completion-diff/type-analysis.json`：1702 个 API 的参数/返回类型逐项结果（`perSdk`、`mismatches`、`arity`）。
- `_stage/completion-diff/parsed-official.json`、`parsed-nyrev.json`：两包的类/函数/变量声明抽取结果（含模块、qualname、参数、类型注释、行号）。
- `_stage/completion-diff/report.md`、`report.json`：上一轮“社区补全库 vs 官方补全库”的文件级/接口级差异报告。

限制：

- 类型一致性是字符串归一化后的比较，不是 mypy/pyright 级别语义检查；对 `Literal`、枚举别名、`Optional`、裸泛型等写法有主观归一化，人工候选已在 2.2 列出。
- 本地官方文档快照缺少 `MiniMapBaseScreen`、`RichTextItem` 的独立完整方法表，相关方法只能对照 `MiniMapUIControl` 或教程，不能百分之百确认类级归属。
- 未比较方法体、文档描述、示例是否逐字一致；补全库的方法体基本都是 `pass`。