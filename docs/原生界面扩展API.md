# 原生界面扩展 API

> 来源与口径
>
> - 官方目前只在《原生界面修改》指南中公开了 `RegisterScreenProxy` / `UnRegisterScreenProxy` 与 `CustomUIScreenProxy`；本文这 6 条用于在已存在界面中挂载自定义控件的接口没有公开文档。
> - 接口签名与定义位置来自 `docs/completion-diff/whitelisted-apis.md` 的白名单清单，并经运行期反射与仓库内补全库校对；语义由 2026-12-16 的游戏内实测整理。除注明「官方」外，下文均为实测或运行期实现推断，不是官方文档原文。
> - 实测目标为内置原生聊天界面 `netease_chat.netease_chat_screen` 与自定义界面 `lifesupport_input_lock.main`。不同原生界面的控件路径可能随版本变化，使用前可用 UI 调试工具确认。

## 用法概览

原生界面中的自定义控件（custom control）通过「注册 → 界面 Push 时创建代理 → 代理操作控件」工作：

1. 准备一个 screen/panel 级的自定义 JSON UI 定义；单独的 image/button 叶子定义不能作为自定义控件插入。
2. 定义代理类，继承 `clientApi.GetCustomUIControlProxyCls()` 返回的基类，并按需重写 `OnCreate` / `OnTick` / `OnDestroy`。
3. 调用 `NativeScreenManager.instance().RegisterCustomControl(...)`，登记目标界面全名、目标父控件完整路径、控件定义全名和代理类模块路径。
4. 目标界面被 Push 时，框架在目标父控件下插入自定义控件、创建代理并调用 `OnCreate`；在代理里用 `GetCustomUIControl()` 取控件，用 `GetCustomData()` 取注册数据。
5. 目标界面 Pop 时框架清理代理与挂载的控件。`UnRegisterCustomControl(...)` 只取消后续界面的挂载，不会立刻移除当前已打开界面里的代理。

```python
import mod.client.extraClientApi as clientApi

NativeScreenManager = clientApi.GetNativeScreenManagerCls()
CustomUIControlProxy = clientApi.GetCustomUIControlProxyCls()

class MyChatPanelProxy(CustomUIControlProxy):
    def OnCreate(self):
        control = self.GetCustomUIControl()
        print(control.FullPath())

NativeScreenManager.instance().RegisterCustomControl(
    [
        "netease_chat.netease_chat_screen",
        "/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel",
    ],
    "my_mod.my_chat_panel",
    "my_mod.client.MyChatPanelProxy",
)
```

## 接口一览

| 接口 | | 描述 |
| --- | --- | --- |
| RegisterCustomControl | 客户端 | 登记要挂载到指定界面的自定义控件与代理类 |
| UnRegisterCustomControl | 客户端 | 取消自定义控件的登记 |
| GetCustomUIControl | 客户端 | 获取当前代理绑定的自定义控件实例 |
| GetCustomData | 客户端 | 获取当前代理的注册数据 |
| FullPath | 客户端 | 获取控件的完整路径 |
| GetLayer | 客户端 | 获取控件当前层级 |

## RegisterCustomControl

客户端

method in mod.client.ui.NativeScreenManager.NativeScreenManager

- 描述

  登记一个要挂载到指定界面父控件下的自定义控件。目标界面每次被 Push 时，框架会创建对应的控件代理并调用其生命周期函数；注册不会修改或替换目标界面已有的控件。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| nativeData | List[str] | `[targetScreenName, targetComponentPath]`。`targetScreenName` 为目标界面全名（`命名空间.画布名`，如 `"netease_chat.netease_chat_screen"`）；`targetComponentPath` 为目标父控件的完整路径（如聊天界面的 `/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel`）。运行期至少读取前两项，实测传入三项时第三项被忽略。 |
| customControlName | str | 要插入的自定义控件定义全名（`命名空间.画布名`，如 `"my_mod.my_chat_panel"`）。实测须为 screen/panel 级 UI 定义，单独的 image/button 定义无法插入。 |
| proxyClassName | str | 自定义控件代理类的完整模块路径（`模块路径.类名`，如 `"my_mod.client.MyChatPanelProxy"`）。该类须继承 `clientApi.GetCustomUIControlProxyCls()` 返回的基类。 |

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| bool | 是否登记成功。实测 `nativeData` 不是 list 或长度不足 2 时返回 False；登记阶段不检查 `proxyClassName` 指向的类是否存在（由运行期实现推断）。 |

- 备注

  - 注册不会影响已经打开的界面；目标界面需要关闭后重新 Push 才会挂载。
  - 实测目标界面不只限于内置原生界面，自定义界面也可以（`lifesupport_input_lock.main`）。
  - 代理类必须继承 `clientApi.GetCustomUIControlProxyCls()` 返回的基类；直接使用补全库中 `mod.client.ui.CustomUIControlProxy.CustomUIControlProxy` 作为基类会被运行期的 `issubclass` 校验判否（实测）。
  - 推出目标界面后，框架调用代理的 `OnCreate`，并在随后把挂载控件的层级设为 20（实测）。
  - 运行期实现中同一目标界面的注册记录按列表保存，可登记多条（由运行期实现推断）。

- 示例

```python
import mod.client.extraClientApi as clientApi

NativeScreenManager = clientApi.GetNativeScreenManagerCls()
CustomUIControlProxy = clientApi.GetCustomUIControlProxyCls()

class MyChatPanelProxy(CustomUIControlProxy):
    def OnCreate(self):
        self.control = self.GetCustomUIControl()

NativeScreenManager.instance().RegisterCustomControl(
    [
        "netease_chat.netease_chat_screen",
        "/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel",
    ],
    "my_mod.my_chat_panel",
    "my_mod.client.MyChatPanelProxy",
)
```

## UnRegisterCustomControl

客户端

method in mod.client.ui.NativeScreenManager.NativeScreenManager

- 描述

  取消 `RegisterCustomControl` 的登记。取消后，目标界面下次被 Push 时不再创建对应的自定义控件和代理。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| nativeData | List[str] | 登记时使用的 `[targetScreenName, targetComponentPath]`。 |
| customControlName | str | 登记时使用的自定义控件定义全名。 |

- 返回值

  无

- 备注

  - 实测返回 `None`，不是 bool。
  - 只移除登记记录，不会立即删除当前已打开界面上的控件或代理；实测取消登记后，已打开界面里的代理和控件仍在（控件层级仍为 20），关闭该界面后 `GetLayer()` 变为 -1，再次打开界面不再出现该控件。

- 示例

```python
NativeScreenManager.instance().UnRegisterCustomControl(
    [
        "netease_chat.netease_chat_screen",
        "/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel",
    ],
    "my_mod.my_chat_panel",
)
```

## GetCustomUIControl

客户端

method in mod.client.ui.CustomUIControlProxy.CustomUIControlProxy

- 描述

  获取当前自定义控件代理所绑定的控件实例。

- 参数

  无

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| BaseUIControl | 通过 `RegisterCustomControl` 挂载的自定义控件实例 |

- 备注

  - 只能在自定义控件代理对象上使用。它不是按路径查找控件的接口；要获取界面中已有的控件，使用 `ScreenNode.GetBaseUIControl`。
  - 实测返回 `BaseUIControl`，可通过 `FullPath()` 取得挂载后的完整路径。

- 示例

```python
class MyChatPanelProxy(clientApi.GetCustomUIControlProxyCls()):
    def OnCreate(self):
        control = self.GetCustomUIControl()
        path = control.FullPath()
        control.SetLayer(30)
```

## GetCustomData

客户端

method in mod.client.ui.CustomUIControlProxy.CustomUIControlProxy

- 描述

  获取创建该代理时使用的原生界面注册数据。

- 参数

  无

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| NativeScreenRegisterData | 注册数据对象；实测可读取 `targetScreenName`、`targetComponentPath`、`customControlName`、`proxyClassName` 属性 |

- 备注

  - 返回值不是 dict；实测是登记时保存在管理器中的同一个注册数据对象。
  - `NativeScreenRegisterData` 当前没有官方文档条目，属性来自运行期实现与实测。

- 示例

```python
class MyChatPanelProxy(clientApi.GetCustomUIControlProxyCls()):
    def OnCreate(self):
        data = self.GetCustomData()
        screen_name = data.targetScreenName
        control_name = data.customControlName
```

## FullPath

客户端

method in mod.client.ui.controls.baseUIControl.BaseUIControl

- 描述

  获取控件在界面中的完整路径。

- 参数

  无

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| str | 控件完整路径，包含引擎的固定层级，以 `/` 开头 |

- 备注

  - 实测通过 `RegisterCustomControl` 挂载到聊天界面根节点下的控件，`FullPath()` 返回 `/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel/lock_root`。
  - 返回的是引擎完整路径，不是 JSON UI 定义里的相对名称。

- 示例

```python
class MyChatPanelProxy(clientApi.GetCustomUIControlProxyCls()):
    def OnCreate(self):
        path = self.GetCustomUIControl().FullPath()
        print(path)
```

## GetLayer

客户端

method in mod.client.ui.controls.baseUIControl.BaseUIControl

- 描述

  获取控件当前层级。

- 参数

  无

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| int | 控件当前层级 |

- 备注

  - 实测通过 `RegisterCustomControl` 挂载的自定义控件，在代理 `OnCreate` 时 `GetLayer()` 为 0，随后框架将其设为 20；在代理里调用 `SetLayer(30)` 后 `GetLayer()` 返回 30。
  - 界面关闭后，原先持有的控件对象调用 `GetLayer()` 返回 -1（实测）。

- 示例

```python
    def OnCreate(self):
        control = self.GetCustomUIControl()
        print(control.GetLayer())
        control.SetLayer(30)
        print(control.GetLayer())
```

## 已知边界

- 本文只覆盖 `docs/completion-diff/whitelisted-apis.md` 中原生界面扩展这一组 6 条接口；数学与 `CustomGoal` 接口不在本文范围。
- 实测只在聊天界面与自定义界面做过，不同原生界面的全名和控件路径会随版本变化。
- 代理类继承错误、控件定义不是 panel/screen 级等失败路径尚未完整实测；注册阶段对代理类不校验（由运行期实现推断）。
