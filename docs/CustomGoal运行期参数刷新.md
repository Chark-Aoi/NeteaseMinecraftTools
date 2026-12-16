# CustomGoal 运行期参数刷新

> 来源与口径
>
> - `CustomGoal` 是服务端 `mod.server.gamePlay.AI.customGoal.CustomGoal`。官方指南《自定义基础生物》第 11 节只说明了 `minecraft:behavior.python_custom:<name>` 的配置和 `__init__` / `CanUse` / `CanContinueToUse` / `CanBeInterrupted` / `Start` / `Tick` / `Stop` 生命周期，没有写到 `OnArgsChanged` 的调用时机，也没有参数刷新接口。
> - 两个补全库的桩只给出 `OnArgsChanged(self, argsJson)`；运行期真实形参名是 `newArgs`，并且运行期还多出一个桩里没有的 `RefreshArgs(argsJson)`。接口签名来自 `docs/completion-diff/whitelisted-apis.md` 与运行期反射，语义来自 2026-12-16 在游戏存档 `LifeSupport_DEV` 内的实测（临时的 `python_custom` 探针与组件组切换）。未注明「官方」的内容均为实测或运行期实现推断，不是官方文档原文。
> - 本文对应清单里服务端的 1 条；另两份实测文档见 [原生界面扩展API](原生界面扩展API.md) 与 [数学补充API](数学补充API.md)，探究这些接口的方法整理在 [探究引擎隐藏接口的方法](探究引擎隐藏接口的方法.md)。

## 作用与边界

`OnArgsChanged` 的用途是让**同一个 `CustomGoal` 实例**在运行期收到新的参数，并不是替换 AI 逻辑类。逻辑仍是原来的 `module_path` + `class_name`，代码根据 `GetArgs()` 或回调参数决定接下来怎么做（切换状态、换目标点、调整数值等）。

运行期从函数名和管理器调用链推断出的引擎侧流程：

1. 实体的行为配置里写 `minecraft:behavior.python_custom:<name>`，其中给出 `module_path`、`class_name`、`arg_dict`。
2. 引擎为实体创建或重建行为树时，`CustomGoalMgr` 按 `module_path` + `class_name` 查找该实体已有的 goal。
3. 第一次没有 goal 时创建实例并调用 `__init__(entityId, argsJson)`。
4. 已经存在 goal 时调用运行期方法 `RefreshArgs(argsJson)`：把 JSON 文本解析进 `mArgs`，再调用 `OnArgsChanged(newArgs)`。
5. 行为树没有变化时不会周期性刷新参数；实测只挂一条常驻 behavior 时没有收到多余回调。

因此，参数刷新可以做到“不重新生成实体、不重载世界”，但真正的 Start / Stop 由引擎在行为树重建时的调度决定，不是回调本身能直接控制的。

## 引擎调用路径

| 场景 | 是否触发 `OnArgsChanged` | 说明 |
| --- | --- | --- |
| 实体首次加载、构造 goal | 构造本身不触发 | `__init__(entityId, argsJson)` 收到 `arg_dict` 对应的 dict；若初始配置里还有同 `module_path` + `class_name` 的后续 behavior，那些条目的参数会触发回调（实测） |
| 运行期添加含 `python_custom` behavior 的组件组 | 是 | 实测 `AddActorComponentGroup` 后行为树重建，依次收到常驻 A 与组件组 B 的参数 |
| 运行期移除该组件组 | 是 | 实测回调回到常驻 A 的参数；组件列表里 B 的 behavior 也随之消失 |
| 只有一条常驻 behavior，运行期间不改配置 | 否 | 不会定时重新解析或回调 |
| 重载 addons / 重载世界 | 会重新创建 goal | 管理器清空目标表，实体重新走 `__init__`；不属于运行期刷新 |

这些回调是异步的：`execute_code` 里刚调用 `AddActorComponentGroup` / `RemoveActorComponentGroup`，同一次执行常常读不到新事件，下一拍或更晚才出现。不要以“当次没收到”判断没有触发。

## 实测调用顺序

测试夹具是一个临时探针 goal `ProbeGoal`（测完已还原）：
- 常驻 behavior `goal_probe_a` 的参数为 `{'tag': 'a', 'n': 1}`；组件组 `lifesupport:goal_probe_b` 里的 behavior `goal_probe_b` 参数为 `{'tag': 'b', 'n': 2}`。
- 两条 behavior 使用同一个 `module_path` 和 `class_name`，因此复用同一个 goal 实例。
- 探针类初始 `CanUse=False`；为了观察执行期生命周期，测试中运行期 monkeypatch 了 `CanUse` / `CanContinueToUse` / `CanBeInterrupted` 返回 True，并记录 `Tick` 次数。这是测试手段，不是接口行为。

运行中 `AddActorComponentGroup('lifesupport:goal_probe_b')` 后，一次回调序列的实测结果为：

```text
Stop(A) → OnArgsChanged(A) → OnArgsChanged(B) → Start(B) → Start(B)
```

其中 `Start(B)` 出现过连续两次；没有找到文档说明这个重复是否稳定，使用时应按幂等处理。移除组件组后观察到 `OnArgsChanged(A)`，随后 `Start(A)`；本次移除前 B 尚未处于执行状态，没有单独验证正在执行 B 时移除的 `Stop(B)` 顺序。

其他实测结论：

- 同一 `module_path` + `class_name` 的多条 behavior 共享同一个 goal 实例；回调按行为树重建后 behavior 的遍历顺序触发（本次 base A 先于组件组 B）。
- 参数值没有变化也会回调。例如切回 A 时会再次收到 A；不要把它当成“值变了”的差异通知。
- 卸载 addons 会重新初始化实体和 goal（实测重载后仍是同一个实体 id，但 goal 被重新创建），不能用重载来实现参数刷新。

## OnArgsChanged

服务端

method in mod.server.gamePlay.AI.customGoal.CustomGoal

- 描述

  当前 goal 的参数被刷新时由引擎调用，传入解析后的参数字典。这是供子类覆写的回调，不会替换 goal 实例。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| newArgs | dict | 新的行为参数字典，来自新 behavior 配置的 `arg_dict`（经 JSON 解析后的 dict）。 |

- 返回值

  无

- 备注

  - 运行期形参名是 `newArgs`；补全库桩和清单写成 `argsJson`，按桩用关键字 `argsJson=` 传参会 `TypeError`，调用方按位置传参即可。
  - 回调和 `GetArgs()` 看到的已经是新参数（实测）；可以直接使用 `newArgs`，也可以再调 `GetArgs()`。
  - 首次构造不会触发；只有参数刷新路径（行为树重建，或手工调用 `RefreshArgs`）会触发。
  - 补全库桩中的默认实现为 `pass`；实际使用时通常由子类覆写。所有方法都在服务器线程（server）调用。
  - 官方文档没有这个方法的条目，官方指南第 11 节也没有提到它；行为以运行期实测为准。

- 示例

```python
import mod.server.extraServerApi as serverApi

CustomGoalCls = serverApi.GetCustomGoalCls()


class MyGoal(CustomGoalCls):
    def __init__(self, entityId, argsJson):
        CustomGoalCls.__init__(self, entityId, argsJson)

    def OnArgsChanged(self, newArgs):
        # 这里拿到的是 dict；此时 self.GetArgs() 已经是新值
        mode = newArgs.get("mode", "patrol")
        print "args changed:", mode, self.GetArgs()
```

## RefreshArgs

服务端

method in mod.server.gamePlay.AI.customGoal.CustomGoal（运行期方法，补全库与官方文档均未提供）

- 描述

  解析 JSON 文本，替换当前 goal 的参数，并调用 `OnArgsChanged(newArgs)`。这是运行期探测到的隐藏方法，不在 `whitelisted-apis.md` 的正式条目里。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| argsJson | str | JSON 文本，例如 `'{"mode": "rush", "speed": 6}'`。**不是 dict**。 |

- 返回值

  无（返回 `None`）

- 备注

  - 运行期实现（由 `func_code.co_names` 推断）：`decode("utf8")` → `json.loads` → 写入 `mArgs` → 调用 `OnArgsChanged(newArgs)`。
  - 传 dict 或 `None` 等非字符串会抛 `AttributeError: 'dict' object has no attribute 'decode'`（`None` 同理），且 `mArgs` 不更新、不回调（实测）。
  - 注意与 `__init__` 的差异：构造时引擎传给 `__init__` 的是 `arg_dict` 对应的 dict；手工调用 `RefreshArgs` 时它要的是 JSON 文本（实测）。
  - 手工调用只验证了参数与回调更新；Start / Stop 是引擎行为树调度的一部分，不会因为单独调用 `RefreshArgs` 自动发生（运行期实现推断；本次没有单独验证运行中手工调用时的 Start / Stop）。
  - 这个名字没有出现在官方/社区补全库，游戏版本升级后以运行期 `dir(serverApi.GetCustomGoalCls())` 的结果为准。

- 示例

```python
import mod.server.extraServerApi as serverApi

CustomGoalCls = serverApi.GetCustomGoalCls()


class MyGoal(CustomGoalCls):
    def __init__(self, entityId, argsJson):
        CustomGoalCls.__init__(self, entityId, argsJson)

    def OnArgsChanged(self, newArgs):
        print "new args:", newArgs


# 仅用于验证方法本身：goal 实例需已构造。
# q = MyGoal(entity_id, {"mode": "patrol"})
# q.RefreshArgs('{"mode": "rush", "speed": 6}')
```

## 配置与运行期切换示例

实体 JSON 节选（字段格式遵循官方指南第 11 节；behavior 名称必须以 `minecraft:behavior.python_custom:` 为前缀）：

```json
{
  "format_version": "1.10.0",
  "minecraft:entity": {
    "description": {
      "identifier": "yourns:your_entity",
      "is_spawnable": true,
      "is_summonable": true
    },
    "components": {
      "minecraft:behavior.python_custom:patrol": {
        "priority": 0,
        "module_path": "your_script_pack.your_goal",
        "class_name": "YourGoal",
        "arg_dict": { "mode": "patrol", "speed": 3 },
        "control_flags": []
      }
    },
    "component_groups": {
      "yourns:rush": {
        "minecraft:behavior.python_custom:rush": {
          "priority": 0,
          "module_path": "your_script_pack.your_goal",
          "class_name": "YourGoal",
          "arg_dict": { "mode": "rush", "speed": 6 },
          "control_flags": []
        }
      }
    }
  }
}
```

运行期切换组件组：

```python
import mod.server.extraServerApi as serverApi

cf = serverApi.GetEngineCompFactory()
ev = cf.CreateEntityEvent(entity_id)

# 触发行为树重建；YourGoal.OnArgsChanged 会异步收到组件组中的参数
ev.AddActorComponentGroup("yourns:rush")

# 恢复常驻参数
ev.RemoveActorComponentGroup("yourns:rush")
```

`AddActorComponentGroup` / `RemoveActorComponentGroup` 返回 bool（实测 True），真正的参数回调和生命周期变化要等引擎处理完行为树。行为是否能同时执行还受 `control_flags` 和优先级影响，这部分按官方指南的冲突规则处理。

## 已知边界

- 实测环境为游戏内服务端，实体类型是 `lifesupport:chip_display`；其他实体类型、带导航/移动的无障碍实体没有逐一复测。
- 触发序列来自临时的双 behavior + 组件组夹具；一次序列里出现过重复 `Start(B)`，没有系统测试不同优先级、不同 `control_flags` 下的完整 Start/Stop 顺序。
- `RefreshArgs` 只测了合法 JSON 文本与错误类型；格式错误的 JSON、Unicode 转义、超长参数没有系统测试。
- 手工调用 `RefreshArgs` 对运行中 goal 是否会立即影响下一次 `Tick` 的参数读取，没有单独做完整闭环验证；本次确认的是调用时 `mArgs`、`GetArgs()` 与回调参数都已更新。
- 官方文档没有 `OnArgsChanged` / `RefreshArgs` 的说明，行为在游戏版本升级后可能变化，建议升级后重新用 `dir` + 实测核对。
