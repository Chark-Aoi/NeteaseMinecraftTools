# Arris JEI 物品管理器 · 接入指南

> 来源：从 ArrisTeam 开源的「农夫乐事」（`ArrisTeam/arrisFarmersDelight`）反推。
> 许可：本文基于该项目（MIT）整理，版权声明与许可全文见根目录 `THIRD_PARTY_NOTICES.md`。
> 农夫乐事的作者 Lovely_小柒丫与 JEI 是同一个程序，所以这份代码是目前最接近一手资料的公开材料。
> 参考仓库：`ArrisTeam/arrisFarmersDelight（未随本仓库分发）`，相关代码在 `bp/arrisFarmersDelightScripts/Compat/Jei/`。
>
> **官方没有任何公开文档。** 下面每个接口签名都是从调用处反推的，签名本身确定，语义边界是推断。
> 凡是推断的地方，正文里会标出来。

---

## 0. 一分钟版

```python
# 1. 拿注册表单例（客户端）
jei = clientApi.ImportModule("arrisJeiScripts.api.jei")
if jei:
    registry = jei.JeiRecipeRegistry.getInstance()

# 2. 登记一个分类
registry.registerRecipeType(
    "my_cutting",                          # 你自己的 tag
    ("mymod:my_machine", 0),               # 分类图标 (物品名, aux)
    ("mymod.jei.cutting", "切割"),          # (语言键, 中文兜底)
    MyRecipe,                              # 配方类
    "my_jei_page.jeiMyRecipe",             # 界面定义路径
    45                                     # 一条配方占多高
)

# 3. 双向索引
registry.setRecipeByResult("my_cutting", ("mymod:output", 0), [recipe])
registry.setRecipeByInput("my_cutting",  ("mymod:input", 0),  [recipe])
```

---

## 1. 拿到注册表

模块路径写死是 `arrisJeiScripts.api.jei`，注册表是它上面的 `JeiRecipeRegistry` 单例。

```python
# Compat/Jei/Registry.py 的写法
from .. import OtherMods
from ...Client.Engine import clientApi, compFactory, levelId

JEI_MODULE = "arrisJeiScripts.api.jei"

def GetJeiApiModule():
    jeiApiModule = OtherMods.find(clientApi.ImportModule, JEI_MODULE)
    if not jeiApiModule:
        return None
    registry = jeiApiModule.JeiRecipeRegistry.getInstance()
    return registry
```

### ImportModule 的三种结果，别只判 None

农夫乐事 `bp/arrisFarmersDelightScripts/Compat/OtherMods.py` 的注释把这件事量过了（3.10 实机，2026-11-26，两端；出处与许可见 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)）：

| 情况 | 结果 |
|---|---|
| 路径第一段不是已加载的脚本根（对方没装、名字写错） | 返回 `None`，不抛 |
| 脚本根在、下面没有这个模块（装的是没有这个模块的旧版本） | 抛 `ImportError: No module named XXX` |
| 模块在、它自己导入时出错 | 把那个异常**原样**抛给调用者，类型和文字都不变 |

官方文档说的"不存在返回 None"只对第一种成立。所以正确的兜底是：

```python
def GetJeiApiModule():
    try:
        mod = clientApi.ImportModule(JEI_MODULE)
    except ImportError:
        return None          # 装了 JEI，但版本里没有这个接口模块
    except Exception:
        return None          # JEI 的模块自己导入出错，不许连累我们
    if not mod:
        return None          # 没装 JEI
    try:
        return mod.JeiRecipeRegistry.getInstance()
    except Exception:
        return None
```

农夫乐事还额外做了"同一个名字出错只打一次日志"的去重——因为 JEI 的每类配方都会各取一次，不去重会刷屏。

---

## 2. 注册配方分类

```python
registry.registerRecipeType(
    recipeTag,       # str：你自己的分类 tag，后面 setRecipeBy* 都用它
    icon,            # tuple (物品名, aux)：分类标签页上的图标
    title,           # tuple (语言键, 中文兜底)
    recipeClass,     # class：你的配方类，见第 5 节
    controlPath,     # str：界面定义里的控件路径，如 "jei_farmers_delight.jeiCookingPotRecipe"
    rowHeight        # int：一条配方在配方页里占多高
)
```

农夫乐事的四个实例，参数取值可以直接参考：

| 分类 | tag | 图标 | 控件路径 | rowHeight |
|---|---|---|---|---|
| 烹饪 | `cooking_pot` | `("arris:cooking_pot", 0)` | `jei_farmers_delight.jeiCookingPotRecipe` | 65 |
| 砧板 | `cutting_board` | `("arris:cutting_board", 0)` | `jei_farmers_delight.jeiCuttingBoardRecipe` | 45 |
| 煎锅 | `skillet` | `("arris:skillet", 0)` | `jei_farmers_delight.jeiSkilletAndStoveRecipe` | 55 |
| 炉灶 | `stove` | `("arris:stove", 0)` | `jei_farmers_delight.jeiSkilletAndStoveRecipe` | 55 |
| 砧板摆盘 | `board_assembly` | `("arris:cutting_board", 0)` | `jei_farmers_delight.jeiBoardAssemblyRecipe` | 56 |

注意煎锅和炉灶**共用一个控件模板**，靠配方类的 `seconds()` 区分。同一套界面要表现不同数据时，这是省事的做法。

### 标题用语言键 + 兜底

```python
TITLE = ("jei.farmersdelight.cooking", "烹饪")
Texts.of(*TITLE)
```

`Texts.of` 的实现（`Client/Texts.py:22`）：

```python
def of(key, default):
    """key 这一句在现在的语言下是什么；没给键、语言文件里没有这一句，用 default。"""
    if not key:
        return default
    found = compFactory.CreateGame(levelId).GetChinese(key)   # 名字叫取中文，实际给当前语言
    if not found or found == key:
        return default
    return found if isinstance(found, str) else found.encode("utf-8")
```

**两个坑**：`GetChinese` 名字叫取中文，实际返回的是**当前语言**的句子；找不到时**原样返回键名**，所以必须判 `found == key`。另外引擎给的是 unicode（Py2），得转成 utf-8 字节串再用——物品名 `GetItemBasicInfo` 也是字节串，混着拼会出错。

---

## 3. 双向索引

```python
registry.setRecipeByResult(tag, (itemName, aux), [recipe, ...])   # 按成品查
registry.setRecipeByInput(tag,  (itemName, aux), [recipe, ...])   # 按原料查用途
```

物品标识统一是 `(物品名, aux)` 二元组。

### 推荐写法：遍历 JEI 已知物品

```python
byResult, byInput = build_indexes()
for itemData in registry.getAllRegisteredItems():
    key = (itemData[0], itemData[1])
    if key in byResult:
        registry.setRecipeByResult(tag, itemData, byResult[key])
    if key in byInput:
        registry.setRecipeByInput(tag, itemData, byInput[key])
```

`getAllRegisteredItems()` 返回 JEI 索引里已有的全部物品。这样做的好处是**不会给 JEI 里不存在的物品建索引**——直接对配方表里每个物品调用也行，但会给尚未注册的物品塞进无用的条目。

### 同一个位置有多种可能：一帧一帧轮换

农夫乐事处理"一格能放好几样"的方式是配方数据里存**数组**，配方页上按帧轮换：

```python
# 数据：{"input": 第一件, "inputs": [全部候选], "output": 成品}
def OnInterval(self):
    inputs = self.recipeData.get("inputs") or ()
    if len(inputs) > 1:
        self.indexTurns = (self.indexTurns + 1) % len(inputs)
        self._show(INPUT, inputs[self.indexTurns])
```

**"按原料查"要把所有候选都登记一遍**，否则从第二件原料查过来会查不到：

```python
for inputItem in inputs:
    byInput.setdefault(inputItem, []).append(record)
```

砧板配方还会把**工具**也当原料登记：

```python
for tool in data.get("tool", []):
    byInput.setdefault((tool, 0), []).append(record)
```

---

## 4. 隐藏原版配方

```python
if getattr(registry, "HIDE_RECIPES", False):
    registry.hideRecipes("mymod:my_dishes", "crafting_table", MyRules.isDishCraft)
```

三个参数：一个来源标识字符串、工作台类型、判定函数（传配方，返回 True 就藏）。

**必须用 `getattr` 而不是直接访问。** `HIDE_RECIPES` 是能力标志，老版本的 JEI 上没有这个属性，直接访问会 `AttributeError`。这是跨模组兼容的标准姿势：

```python
if getattr(registry, "SOME_CAPABILITY", False):
    registry.someNewMethod(...)
```

农夫乐事的场景：装了沉浸式交互前置时，三明治改在砧板上摆，工作台那条配方做不出来，所以要藏掉——**藏不藏和服务端拦不拦是同一个开关**，配置里关掉就两边都不动。

---

## 5. 配方类

```python
class MyRecipe:
    def __init__(self, screenNode, recipeControl, recipeData, recipeIndex, itemData):
        self.screenNode    = screenNode      # 所在的 ScreenNode
        self.recipeControl = recipeControl   # 你的界面控件实例
        self.recipeData    = recipeData      # 你登记时塞进去的任意数据，原样回来
        self.recipeIndex   = recipeIndex     # 第几条
        self.itemData      = itemData        # 当前查询的物品
        self.indexTurns    = 0               # 轮播索引，自己维护

    def OnCreate(self):
        """创建配方 UI 时调一次：把控件填满"""

    def OnInterval(self):
        """轮播：有多个可换物品的位置换下一个"""
```

两个回调都是**可选**的，但至少要实现 `OnCreate`，否则界面是空的。

`recipeData` 完全自由。农夫乐事有两种写法：

- 烹饪：直接把配方字典传进去，读 `self.recipeData["CookResult"]`
- 砧板：包一层 `{"recipe": {...}}`，读 `self.recipeData["recipe"]["output"]`

包一层的写法更好，因为以后要加元数据不会破坏已有读取。

### 画物品

```python
render = self.recipeControl.GetChildByPath(path + "/item_cell/item/item_renderer")
if not render:
    return
render.SetVisible(True)
render.asItemRenderer().SetUiItem(name, aux)
```

控件路径里 `/item_cell/item/item_renderer` 是**约定**，你的界面模板里必须用这套嵌套结构。农夫乐事的 `INPUT_PATH = "/bg/stack_panel/input_panel/jeiInputItemRender%d"` 配合 `% (index+1)` 批量画格子。

### 画文字

```python
label = self.recipeControl.GetChildByPath("/bg/timer")
label.asLabel().SetText(Texts.fill(SECONDS[0], SECONDS[1], shownSeconds(self.seconds())))
```

`Texts.fill(key, default, values)` 处理带占位的句子。它有个细节：**数字先按中文那句的占位类型转换**，因为别的语言常把 `%d` 写成 `%s`，6.0 照原样填进去会显示成 "6.0"。

```python
def _likeDefault(default, values):
    kinds = [match.group(1) for match in _PLACE.finditer(default) if match.group(1)]
    return tuple(int(value) if index < len(kinds) and kinds[index] in ("d", "i") and isinstance(value, _NUMBERS) else value
                 for index, value in enumerate(values))
```

---

## 6. 悬停文本

```python
def SetHoverText(recipeControl, renderPath, itemName, aux=0, userData=None, extra=None):
    """设置物品鼠标悬停文本；extra 是再加在最后的一行（说明这个位置的东西怎么用）"""
    hoverTextControl = recipeControl.GetChildByPath(renderPath + "/button_ref/hover/hover_text")
    if not hoverTextControl:
        return

    itemComp = compFactory.CreateItem(levelId)
    if userData:
        hoverText = itemComp.GetItemFormattedHoverText(itemName, aux, False, userData)
    else:
        hoverText = itemComp.GetItemFormattedHoverText(itemName, aux, False)

    namespace = itemName.split(":")[0].capitalize()
    hoverText += "\n§9" + namespace          # 命名空间，蓝色
    if extra:
        hoverText += "\n§7" + extra           # 附加说明，灰色
    hoverTextControl.SetPropertyBag({"#hover_text": hoverText})
```

**控件路径 `/button_ref/hover/hover_text` 是 JEI 的界面模板约定**，写死的。你自己的模板里也必须用这套嵌套，否则拿不到悬停控件（`GetChildByPath` 返回 None，函数静默返回）。

`GetItemFormattedHoverText(itemName, aux, False, userData)` 的第三个参数固定 `False`，第四个 `userData` 是可选的物品自定义数据（附魔、耐久之类）。

`§9` 是 MC 的颜色代码，蓝色；`§7` 是灰色。

---

## 7. 注册时机

```python
from ...QuModLibs.Client import Listen

@Listen("UiInitFinished")
def OnUiInitFinished(args):
    RegisterCuttingBoardRecipes()
    RegisterCookingPotRecipes()
    RegisterSkilletRecipes()
    RegisterStoveRecipes()
```

**必须是 `UiInitFinished`。** 更早的时候界面控件还没建，`registerRecipeType` 拿不到控件路径。

原生系统写法：

```python
class MyClientSystem(ClientSystem):
    def __init__(self, namespace, systemName):
        ClientSystem.__init__(self, namespace, systemName)
        self.ListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(),
                            "UiInitFinished", self, self.OnUiInitFinished)
```

---

## 8. 界面 JSON

配方页的界面定义在资源包里。农夫乐事的是 `rp/ui/jei_farmers_delight.json`（62362 B，取自 [refs/arrisFarmersDelight](../refs/arrisFarmersDelight/)，MIT），命名空间 `jei_farmers_delight`，顶层有四个模板：

- `jeiCookingPotRecipe`
- `jeiCuttingBoardRecipe`
- `jeiSkilletAndStoveRecipe`
- `jeiBoardAssemblyRecipe`

**最快的起步方式：拷一份改。** 里面所有 `item_cell/item/item_renderer` 和 `button_ref/hover/hover_text` 的结构都是 JEI 认的，改坏就取不到控件。

---

## 9. 三个必须知道的限制

### ① 配方表是冻结的

农夫乐事 `bp/arrisFarmersDelightScripts/Compat/Jei/CookingPot.py` 的注释原话：

> 登记之后表又变了（下游晚到的配方、被移除的配方），JEI 里还是登记那一刻的样子

所以你的配方表必须在 `UiInitFinished` **之前**就准备好。之后动态加配方不会反映到 JEI 里。要支持动态配方，得自己在 `OnCreate` 里重新查表。

### ② 只在客户端

所有登记都是 `clientApi`。服务端不做任何 JEI 相关的事。

### ③ 标签成员要在登记时取

农夫乐事按标签登记配方时，会去问引擎"这个标签现在有哪些成员"，而不是查静态词表：

```python
def records():
    found = [([inputItem], data) for inputItem, data in CuttingBoardDict.items()]
    found += [(tagInputs(tag), data) for tag, data in sorted(CuttingTagDict.items())]
    return [(inputs, data) for inputs, data in found if inputs]   # 一个成员都没有的标签配方不登
```

注释里写：单人游戏里登记时引擎口已准备好，**远端客户端没量过**——没准备好时按静态词表，会少列别的模组的成员。

---

## 10. 完整骨架

```python
# MyModClient.py
# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi

ClientSystem = clientApi.GetClientSystemCls()
JEI_MODULE = "arrisJeiScripts.api.jei"


class MyModClient(ClientSystem):
    def __init__(self, namespace, systemName):
        ClientSystem.__init__(self, namespace, systemName)
        self.ListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(),
                            "UiInitFinished", self, self.OnUiInitFinished)

    def OnUiInitFinished(self, args):
        registry = self._jeiRegistry()
        if not registry:
            return
        self._register(registry)

    def _jeiRegistry(self):
        try:
            mod = clientApi.ImportModule(JEI_MODULE)
        except ImportError:
            return None
        except Exception:
            return None
        if not mod:
            return None
        try:
            return mod.JeiRecipeRegistry.getInstance()
        except Exception:
            return None

    def _register(self, registry):
        TAG = "my_cutting"
        registry.registerRecipeType(
            TAG,
            ("mymod:my_machine", 0),
            ("mymod.jei.cutting", "切割"),
            MyRecipe,
            "my_jei_page.jeiMyRecipe",
            45
        )
        byResult, byInput = {}, {}
        for recipe in MY_RECIPES:
            data = {"recipe": recipe}
            byResult.setdefault(recipe["output"], []).append(data)
            for item in recipe["inputs"]:
                byInput.setdefault(item, []).append(data)
        for itemData in registry.getAllRegisteredItems():
            key = (itemData[0], itemData[1])
            if key in byResult:
                registry.setRecipeByResult(TAG, itemData, byResult[key])
            if key in byInput:
                registry.setRecipeByInput(TAG, itemData, byInput[key])


class MyRecipe:
    def __init__(self, screenNode, recipeControl, recipeData, recipeIndex, itemData):
        self.recipeControl = recipeControl
        self.recipeData = recipeData
        self.indexTurns = 0

    def OnCreate(self):
        recipe = self.recipeData["recipe"]
        path = "/bg/input"
        render = self.recipeControl.GetChildByPath(path + "/item_cell/item/item_renderer")
        if render:
            name, aux = recipe["inputs"][0]
            render.asItemRenderer().SetUiItem(name, aux)
            self._hover(path, name, aux)

    def OnInterval(self):
        recipe = self.recipeData["recipe"]
        if len(recipe["inputs"]) > 1:
            self.indexTurns = (self.indexTurns + 1) % len(recipe["inputs"])
            path = "/bg/input"
            render = self.recipeControl.GetChildByPath(path + "/item_cell/item/item_renderer")
            if render:
                name, aux = recipe["inputs"][self.indexTurns]
                render.asItemRenderer().SetUiItem(name, aux)
                self._hover(path, name, aux)

    def _hover(self, path, name, aux):
        ctrl = self.recipeControl.GetChildByPath(path + "/button_ref/hover/hover_text")
        if not ctrl:
            return
        comp = clientApi.GetEngineCompFactory().CreateItem(clientApi.GetLevelId())
        ctrl.SetPropertyBag({"#hover_text": comp.GetItemFormattedHoverText(name, aux, False)})
```

---

## 11. 还没确认的

下面这些只能靠试，或者拿到 JEI 行为包后 grep `arrisJeiScripts` 看它自己怎么实现：

- `registerRecipeType` 各参数的**类型约束**（`rowHeight` 是像素还是别的单位？农夫乐事用 45/55/56/65，看数值像像素）
- `setRecipeByResult` 里 recipe 列表的**顺序语义**（是显示顺序还是查询顺序？）
- `hideRecipes` 判定函数的**完整契约**（除了配方还收到什么？返回 True 藏的粒度是单条还是整类？）
- 界面 JSON 里除 `item_cell/item/item_renderer`、`button_ref/hover/hover_text` 之外还有哪些**约定路径**
- `getAllRegisteredItems()` 返回的元素是 tuple 还是对象（农夫乐事用 `itemData[0]`、`itemData[1]` 索引，所以是类 tuple 的东西，但有没有更多字段不清楚）
- 有没有**搜索 / 排序**相关的接口（农夫乐事的 `Shared/Rules/PotSearch.py` 是照 JEI 的 `core/search.py` 自己重写的搜索，说明 JEI 的搜索逻辑不在这个 api 模块里）

---

## 12. 参考

- 参考仓库：`ArrisTeam/arrisFarmersDelight`（MIT，Copyright (c) 2025 lovely_xiaoqi；本仓库以 submodule 固定在 [refs/arrisFarmersDelight](../refs/arrisFarmersDelight/)，未随包分发）
- JEI 接入代码：`bp/arrisFarmersDelightScripts/Compat/Jei/`（Registry.py、JeiClient.py、CookingPot.py、CuttingBoard.py、CookPages.py、Skillet.py、Stove.py、BoardAssembly.py）
- 界面模板：`rp/ui/jei_farmers_delight.json`
- 跨模组取模块的完整兜底：`bp/arrisFarmersDelightScripts/Compat/OtherMods.py`
- 文本本地化：`bp/arrisFarmersDelightScripts/Client/Texts.py`

### 备选方案

如果拿不到 JEI，`Nothing-cell-bit/netease-recipe-viewer` 是网易版的独立实现（0 star，2026-10 更新，API 1.7 有六份中文文档）。走的是 `ImportModule('RecipeViewer.api')`，提供 `open_viewer` / `register_recipe_transfer_handler` / `register_recipe_query_handler`。未验证。
