# 白名单内、文档未覆盖的接口

> **来源与口径**
>
> - 候选集：`docs/completion-diff/undocumented-apis.md` 的 200 个可调用项（社区补全库 `mc-netease-sdk-nyrev` 3.10.0.81447 与官方文档的差集）。
> - 白名单：`modsdk_mcp_server/docs/审核与下架/Python模块白名单.md`（官网同步，456 个唯一模块）。送审编译会拦截不在表内的模块导入，故只保留模块名在表内的接口。
> - 运行期形参：游戏内反射得到（`func_code.co_varnames`），用于校对补全库的 stub 签名。
> - `modsdk_mcp_server/` 不随本仓库分发；两个补全库随仓库保留在 `.venv/` 与 `.venv27/` 的 `Lib/site-packages/` 下。本文只列符号与签名。客户端 6 条原生界面扩展接口的详细说明与示例见 [原生界面扩展API](../原生界面扩展API.md)；通用 8 条数学补充接口见 [数学补充API](../数学补充API.md)；服务端 1 条 `CustomGoal` 运行期参数刷新接口见 [CustomGoal运行期参数刷新](../CustomGoal运行期参数刷新.md)。探究这些隐藏接口的方法见 [探究引擎隐藏接口的方法](../探究引擎隐藏接口的方法.md)。

## 摘要

- 200 个可调用项分布在 26 个模块里，**只有 5 个模块在白名单内**，对应 **15 个接口**。
- 其余 **185 个接口**所属模块不在表内：`apolloCommon.*` 67、`lobbyGame.*` 50、`lobby.*` 1、`master.*` 34、`service.*` 18（共 170，服务端框架侧），以及 `mod/` 下 4 个文件 15 条（`bookManager.py` 4、`richText.py` 1、`masterSystem.py` 4、`serviceSystem.py` 6）。
- 25 个未文档事件全部来自 `lobbyGame/serverEvent.py`(14)、`master/serverEvent.py`(10)、`service/serverEvent.py`(4)，模块均不在白名单内，**可用事件为 0**。
- 15 条里 **14 条的文档签名与运行期形参一致**；`CustomGoal.OnArgsChanged` 文档写 `argsJson`、引擎实际形参是 `newArgs`，按文档传关键字参数会 `TypeError`。

---

## 一、客户端（6 条）

### mod.client.ui.CustomUIControlProxy

#### CustomUIControlProxy.GetCustomUIControl
- 文档签名：`GetCustomUIControl()`
- 类型注释：`() -> BaseUIControl`
- 返回：`BaseUIControl`
- 定义位置：`.venv/Lib/site-packages/mod/client/ui/CustomUIControlProxy.py:30`

#### CustomUIControlProxy.GetCustomData
- 文档签名：`GetCustomData()`
- 类型注释：`() -> NativeScreenRegisterData`
- 返回：`NativeScreenRegisterData`
- 定义位置：`.venv/Lib/site-packages/mod/client/ui/CustomUIControlProxy.py:34`

### mod.client.ui.NativeScreenManager

#### NativeScreenManager.RegisterCustomControl
- 文档签名：`RegisterCustomControl(nativeData, customControlName, proxyClassName)`
- 类型注释：`(List[str, str], str, str) -> bool`
- 运行期形参：`self, nativeData, customControlName, proxyClassName`；局部变量 `targetScreenName, targetComponentPath, nativeScreenRegisterData, registerList, data`
- 返回：`bool`
- 定义位置：`.venv/Lib/site-packages/mod/client/ui/NativeScreenManager.py:11`

#### NativeScreenManager.UnRegisterCustomControl
- 文档签名：`UnRegisterCustomControl(nativeData, customControlName)`
- 类型注释：`(List[str, str], str) -> None`
- 返回：`None`
- 定义位置：`.venv/Lib/site-packages/mod/client/ui/NativeScreenManager.py:15`

### mod.client.ui.controls.baseUIControl

#### BaseUIControl.FullPath
- 文档签名：`FullPath()`
- 类型注释：`() -> str`
- 返回：`str`
- 定义位置：`.venv/Lib/site-packages/mod/client/ui/controls/baseUIControl.py:430`

#### BaseUIControl.GetLayer
- 文档签名：`GetLayer()`
- 类型注释：`() -> int`
- 返回：`int`
- 定义位置：`.venv/Lib/site-packages/mod/client/ui/controls/baseUIControl.py:434`

---

## 二、通用（8 条）

### mod.common.utils.mcmath

#### Quaternion.RotationTo
- 文档签名：`RotationTo(start=Vector3.Up(), end=Vector3.Up())`
- 类型注释：`(Vector3, Vector3) -> 'Quaternion'`
- 返回：`Quaternion`
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:321`

#### Quaternion.LookDirection
- 文档签名：`LookDirection(direction=Vector3.Backward(), up=Vector3.Up())`
- 类型注释：`(Vector3, Vector3) -> 'Quaternion'`
- 返回：`Quaternion`
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:326`

#### Quaternion.HasRotation
- 文档签名：`HasRotation()`
- 类型注释：`() -> bool`
- 返回：`bool`
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:378`

#### Quaternion.wxyz
- 文档签名：`wxyz()`
- 类型注释：`() -> List[float, float, float, float]`
- 返回：`List[float, float, float, float]`
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:405`

#### Quaternion.EulerAnglesZYX
- 文档签名：`EulerAnglesZYX()`
- 类型注释：`() -> Vector3`
- 返回：`Vector3`
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:435`

#### Matrix.SetListData
- 文档签名：`SetListData(data)`
- 类型注释：`(List[float]) -> None`
- 返回：`None`
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:568`

#### Matrix.QuaternionToMatrix
- 文档签名：`QuaternionToMatrix(wxyz)`
- 类型注释：`(Tuple[float, float, float, float]) -> 'Matrix'`
- 返回：`Matrix`
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:574`

#### Matrix.DecomposeByQuaternion
- 文档签名：`DecomposeByQuaternion(wxyz)`
- 类型注释：`(Tuple[float, float, float, float]) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]`
- 返回：`(Vector3, Vector3)` 形状的二元组
- 定义位置：`.venv/Lib/site-packages/mod/common/utils/mcmath.py:646`

---

## 三、服务端（1 条）

### mod.server.gamePlay.AI.customGoal

#### CustomGoal.OnArgsChanged
- 文档签名：`OnArgsChanged(argsJson)`
- 类型注释：`(dict) -> None`
- **运行期形参：`newArgs`**（与文档不同）
- 返回：`None`
- 定义位置：`.venv/Lib/site-packages/mod/server/gamePlay/AI/customGoal.py:35`

---

## 附：只在运行期才出现的模块级名字

补全库的 stub 里没有下面这些模块级函数，它们是引擎加载后在模块上多出来的（名字里带 `Versi0n` / `exceptV` 一类后缀，像是版本标记）。按 stub 的写法去调会 `AttributeError`，要用得按运行期名字：

| 模块 | 运行期模块上多出的名字 |
|---|---|
| `mod.client.ui.CustomUIControlProxy` | `GetCustomUIControl_01dVersi0n` |
| `mod.client.ui.NativeScreenManager` | `OnPopScreenEvent_newVersi0n` |
| `mod.client.ui.controls.baseUIControl` | `IsAnimEndCallbackRegistered_newVersi0n` |
| `mod.client.ui.richText` | `createLinkItem_exceptV` |

> 另有一处运行期差异：`CustomGoal.OnArgsChanged` 的形参在引擎里是 `newArgs`，不是文档里的 `argsJson`。