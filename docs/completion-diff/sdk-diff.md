# 官方 SDK 与社区补全库的结构差异

> **来源与口径**
>
> - 比对对象：官方 `mc-netease-sdk` 3.10.0.81573（`.venv27/`，Python 2.7）与社区 `mc-netease-sdk-nyrev` 3.10.0.81447（`.venv/`，Python 3.12）。
> - 生成脚本：[inventory.py](inventory.py)，用 `ast` + `tokenize` 解析两个 `site-packages`。
> - 本文只记录**差异摘要与统计**（模块/类/函数计数、签名与类型注释的变化条目），不包含 SDK 源码，也不导出完整接口表。
> - 两个 SDK 随本仓库保留在 `.venv27/Lib/site-packages/` 与 `.venv/Lib/site-packages/` 下（见 [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md)），复现前确认这两个目录存在。

---

# mc-netease-sdk-nyrev 与官方 mc-netease-sdk 接口比对

生成时间：2026-12-15T18:08:06.211Z；复核时间：2026-12-15T18:11:54.180Z

- 官方包：mc-netease-sdk 3.10.0.81573（Python 2.7 环境）
- 社区包：mc-netease-sdk-nyrev 3.10.0.81447（Python 3.12 环境）
- 范围：共享模块（apolloCommon/lobby/lobbyGame/master/mod/service + mod_log.py）的 class/def/@ 声明和 # type 注释；不比较方法体、导入和文档。
- 完整原始数据在 report.json；本文件已把签名/基类的纯写法差异单独归类。

## 结论摘要
- 模块：官方 295，社区 246；共享 244。社区删除 51 个，新增 2 个。
- 文件哈希：共享模块中 211 个哈希不同，33 个相同；哈希相同但接口有差异的模块 0 个。
- 共享模块接口：类 +3、函数/方法 +31，无删除；真实签名变化 2 条，真实基类变化 1 条。
- 把 2 个新增模块也算上：相对官方新增 5 个类、50 个函数/方法（共享模块 3 类 / 31 个，新增模块 2 类 / 19 个）。
- 类型注释覆盖（共享模块函数/方法）：官方 2193/2355（93.1%），社区 2318/2386（97.2%）。带 # type 的变量/属性：官方 4 处，社区 113 处。
- 需要特别核对：Quaternion.Euler 参数名从 roll/pitch/yaw 改为 x/y/z；PhysxComponentServer.SetActorFlag 多了参数 val；CustomUIScreenProxy 的基类从 ScreenBase 变成 object。

## 模块层
- 删除的 51 个模块按顶层分组：MC 4、Meta 5、Preset 42。
- 新增模块：mod/client/ui/miniMapBaseScreen.py、mod/client/ui/richText.py。
- mod/client/ui/miniMapBaseScreen.py：类 MiniMapBaseScreen(ScreenNode)；13 个函数/方法：MiniMapBaseScreen.__init__、MiniMapBaseScreen.AddEntityMarker、MiniMapBaseScreen.RemoveEntityMarker、MiniMapBaseScreen.AddStaticMarker、MiniMapBaseScreen.RemoveStaticMarker、MiniMapBaseScreen.ZoomIn、MiniMapBaseScreen.ZoomOut、MiniMapBaseScreen.ZoomReset、MiniMapBaseScreen.SetHighestY、MiniMapBaseScreen.AddEntityTextMarker、MiniMapBaseScreen.RemoveEntityTextMarker、MiniMapBaseScreen.AddStaticTextMarker、MiniMapBaseScreen.RemoveStaticTextMarker。
- mod/client/ui/richText.py：类 RichTextItem(object)；6 个函数/方法：RichTextItem.__init__、RichTextItem.readRichText、RichTextItem.clearRichText、RichTextItem.registerLinkItemClickCallback、RichTextItem.registerButtonItemClickCallback、RichTextItem.registerRichTextFinishCallback。
- 共享模块里哈希不同且接口有差异的模块 201 个；哈希不同但接口无差异 10 个；哈希相同但接口有差异 0 个。

## 接口变化总览（共享模块）

| 项 | 数量 | 说明 |
| --- | --- | --- |
| 类：新增 | 3 | 共享模块内；新增模块里的 2 个类另列 |
| 类：删除 | 0 | |
| 类：基类变化 | 9 | 真实 1 条；其余 8 条是显式补 object |
| 类：装饰器变化 | 0 | |
| 函数/方法：新增 | 31 | 共享模块内；新增模块里的 19 个另列 |
| 函数/方法：删除 | 0 | |
| 函数/方法：参数签名变化 | 11 | 真实 2 条；其余 9 条是字面量写法/编码差异 |
| 函数/方法：类型注释新增 | 101 | |
| 函数/方法：类型注释删除 | 5 | 都在 ScreenNode |
| 函数/方法：类型注释内容不同 | 618 | 去掉引号/空白后仍不同；至少 13 条只是斜杠联合写法改成竖线 |
| 函数/方法：仅类型写法变化 | 1432 | 引号/空白差异 |
| 函数/方法：装饰器变化 | 0 | |
| 带类型注释的变量/属性：新增 | 110 | |
| 带类型注释的变量/属性：删除 | 1 | |
| 带类型注释的变量/属性：类型内容变化 | 0 | |

## 真实差异（非写法）

### 签名
- mod/common/utils/mcmath.py :: Quaternion.Euler：官方 roll=0.0, pitch=0.0, yaw=0.0 -> 社区 x=0.0, y=0.0, z=0.0。
- mod/server/component/physxCompServer.py :: PhysxComponentServer.SetActorFlag：官方 self, flag -> 社区 self, flag, val。
- 源文件核对：官方 mcmath.py:112 为 def Euler(roll=0.0, pitch=0.0, yaw=0.0):；社区 mcmath.py:305 为 def Euler(x=0.0, y=0.0, z=0.0):。
- 源文件核对：官方 physxCompServer.py:121 为 def SetActorFlag(self, flag):；社区 physxCompServer.py:123 为 def SetActorFlag(self, flag, val):。
- 语义提示：Quaternion.Euler 的位置参数调用不受影响，但使用 roll/pitch/yaw 关键字调用会失败；SetActorFlag 的 val 在社区版是额外必填参数。
- 另外 9 条签名差异只是字面量写法：7 条是默认字符串单双引号不同，2 条是把颜色默认值的十六进制转义写成 §f（如 SetNotifyMsg、NotifyOneMessage）。

### 基类
- mod/client/ui/CustomUIScreenProxy.py :: CustomUIScreenProxy：官方基类 ScreenBase -> 社区基类 object。
- 源文件核对：官方 CustomUIScreenProxy.py:2；社区 CustomUIScreenProxy.py:7。
- 另外 8 条基类变化只是把隐式 object 写成显式 object，不算语义变化。

## 类型注释
- 内容差异 618 处（去掉引号/空白后）：去掉引号/空白后内容仍不同；至少 13 条只是把旧式 / 联合类型改成竖线写法，其余包含 Callable、List/Union、参数类型补全等变化。
- 仅写法变化 1432 处（引号/空白），例如返回值类型 'bool' 改成 bool、'Tuple[float,float]' 改成 Tuple[float, float]。
- 类型注释被删除 5 处：mod/client/ui/screenNode.py :: ScreenNode.Update、mod/client/ui/screenNode.py :: ScreenNode.Destroy、mod/client/ui/screenNode.py :: ScreenNode.Create、mod/client/ui/screenNode.py :: ScreenNode.OnDeactive、mod/client/ui/screenNode.py :: ScreenNode.OnActive（官方均为 () -> 'None'）。
- 带 # type 的变量/属性新增 110 处、删除 1 处：mod/client/plugin/illustratedBook/comp/baseComp.py :: self.recycled = ''（官方 bool）。
- 新增类型注释最多的模块：mod/common/utils/mcmath.py 81、mod/common/mod.py 5、mod/client/ui/NativeScreenManager.py 4、mod/client/ui/CustomUIScreenProxy.py 3、mod/client/ui/CustomUIControlProxy.py 2、mod/client/ui/viewBinder.py 2、mod/server/blockEntityData.py 2、mod/common/system/baseSystem.py 1、mod/server/gamePlay/AI/customGoal.py 1。

## 重点核对
- mcmath：官方 81 个函数/方法，社区 96 个；新增类型注释 81 处，新增函数/方法 15 个，签名变化 1 处。新增成员：Vector3.x、Vector3.y、Vector3.z、Quaternion.x、Quaternion.y、Quaternion.z、Quaternion.w、Quaternion.RotationTo、Quaternion.LookDirection、Quaternion.roll、Quaternion.pitch、Quaternion.yaw、Quaternion.HasRotation、Quaternion.wxyz、Quaternion.EulerAnglesZYX。
- CreateDrawing（EngineCompFactoryClient）：官方 (str) -> 'DrawingCompClient'；社区 (str) -> DrawingCompClient（只是引号写法）。
- CreateDimension（EngineCompFactoryClient）：官方 (int) -> 'dimensionCompClient'；社区 (int) -> DimensionCompClient（类名大小写修正）。
- CreateDimension（EngineCompFactoryServer）：官方 (Union[str,int]) -> 'DimensionCompServer'；社区 (str | int) -> DimensionCompServer（联合类型写法改写）。
- CreateDimension（DimensionCompServer）：官方 (int) -> 'bool'；社区 (int) -> bool（只是引号写法）。
- BaseUIControl：官方类 BaseUIControl；社区类 BaseUIControl；官方 __init__ 无；社区 __init__ BaseUIControl.__init__(self, screenNode, path)。
- ScreenNode：官方类 ScreenNode；社区类 ScreenNode；官方 __init__ 无；社区 __init__ ScreenNode.__init__(self, namespace, name, param=None)。
- 其他补全：BlockEntityData 新增 2 处类型注释；CustomUIControlProxy 新增 NativeScreenRegisterData 类和 GetCustomData 方法，__init__ 补类型；NativeScreenManager 新增 4 处类型注释和 instance 函数；ViewBinder 新增 2 处类型注释。
- 共享模块新增类：mod/client/extraClientApi.py :: __NativeScreenManagerModule、mod/client/ui/CustomUIControlProxy.py :: NativeScreenRegisterData、mod/common/minecraftEnum.py :: _MinecraftEnumModule。
- 新文件：miniMapBaseScreen.py 提供 MiniMapBaseScreen，richText.py 提供 RichTextItem（官方两文件均不存在）。

## 变更最多的模块

| 模块 | 变更条目数 |
| --- | --- |
| mod/client/extraClientApi.py | 119 |
| mod/common/utils/mcmath.py | 107 |
| mod/client/component/actorRenderCompClient.py | 78 |
| mod/common/minecraftEnum.py | 78 |
| mod/server/component/engineCompFactoryServer.py | 73 |
| mod/server/component/gameCompServer.py | 71 |
| mod/client/ui/controls/baseUIControl.py | 69 |
| mod/server/component/physxCompServer.py | 67 |
| mod/server/component/playerCompServer.py | 64 |
| mod/server/component/itemCompServer.py | 61 |
| mod/client/component/engineCompFactoryClient.py | 60 |
| mod/client/component/modelCompClient.py | 56 |
| mod/server/extraServerApi.py | 48 |
| mod/client/component/gameCompClient.py | 46 |
| mod/client/component/cameraCompClient.py | 44 |

## 解析说明与限制
- 只抽取 class/def/@ 声明与 # type 注释；不追踪方法体行为、导入别名、docstring 文案和运行时语义。
- 类/函数统计只覆盖共享模块；删除的 51 个模块（MC/Meta/Preset）未解析接口，新增模块的接口单列。
- 类型比较先去掉引号与空白；618 处内容不同里既有写法改写也有类型补全/修正，不等同于 618 个运行时行为变化。
- 变量/属性只统计带 # type 注释的赋值，不是完整成员变量清单。
- 自检：官方和社区未归类的 type 注释/头均为 0；哈希相同但接口有差异的模块为 0；签名变化已对照源文件复核。
- parsed-official.json 和 parsed-nyrev.json 是解析中间产物。

## 输出
- report.json：完整差异记录，以及 refined 字段里的噪声归类和源文件行号。
- parsed-official.json、parsed-nyrev.json：两边的声明解析中间产物。