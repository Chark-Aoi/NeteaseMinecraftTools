# _gltest — GLSL 离线实验台

moderngl + pcpp + PyGLM，用来在不开游戏、不写 C++ 的情况下验着色器。

## 依赖

```bash
python -m pip install moderngl pcpp PyGLM
```

PyGLM 给矩阵（`glm.perspective` / `lookAt` / `mat4`），pcpp 是纯 Python 的 C99 预处理器。

## 三个脚本

**`pack_test.py`** —— 定点打包验证。一条线段塞进一个 float（24 位 = 两端各 12 位，16³ 格每轴 4 位），GPU 上拆开还原。顺带验 float32 精确整数上限是 2²⁴。

**`pcpp_kb3.py`** —— 把网易 99 个 shader 全过一遍预处理器 + 编译器。当前 98/99 通过。

**`render_netease.py`** —— 拿真的网易 shader（`netease_color.vertex`）渲染出一个立方体，出 PNG。

## 三个必须知道的坑

**头文件有三处，内容和数量都一样。** 完整 51 个 `.h` 在三处：

| 来源 | 路径 |
|---|---|
| 开发包 | `MCStudioDownload/game/MinecraftPE_Netease/3.10.0.467018/data/shaders/glsl` |
| 网易发行版 | `FeverApps/MCBedrock/data/shaders/glsl` |
| mcdk 知识库 | `mcdk-assistant/knowledge/GameAssets/resource_packs/vanilla/shaders/glsl` |

注意是 `data/shaders/glsl`，跟 `resource_packs` 平级，不在它下面。

三方逐字节比对（归一化 CRLF 后），差异只有两处：

- `uniformAnimationConstants.h` —— **开发版 == 发行版**（`TEXTURE_10`），知识库是旧的 `TEXTURE_6`
- `neteaseModelVertexUtil.h` —— **知识库 == 开发版**（5147 B），发行版多 2 个字节的行尾 tab

配套 shader 的差异：

- `pbr_material.fragment` —— **开发版 == 发行版**（61548 B），知识库多 145 B，多出
  `NTES_ANIMATED_MODEL_BATCH_TEXTURE` 分支（走 `PBR_EXTRA_TEXTURE` 宏）
- `netease_selection_dim.fragment` —— 开发版和发行版都有，知识库缺
- `pbr_lysk_eye_material.vertex` —— **知识库 == 开发版**（4341 B），发行版少 6 B

所以知识库那份是更早的构建，开发版和发行版几乎完全一致（51+60+118 个文件里只有 2 处不同）。
**要用就用开发版或发行版的**，知识库那份在批量贴图那条路上跟它们对不上。

`resource_packs/vanilla_netease/shaders/glsl` 里另有 18 个网易私有头（`pbr_util.h`、
`shadow_util.h`、`uniformExtraVectorConstants.h` 那批），内容与上面完全重复，不用单独找。

脚本现在默认用**开发包**那份（`pcpp_kb3.py` 的 `KB` 变量）。

**include 路径要剥掉 `shaders/` 前缀。** 网易写 `#include "shaders/util.h"`，但头文件是平铺在 `glsl/` 下的，直接找找不到。

**要删掉 ES 的 precision 语句。** 桌面 GL 330 不认 `precision highp float;`，报 `syntax error, unexpected reserved word "float"`。这一条卡掉了 20 个 shader。

**别把 `UV` / `NORMAL` / `COLOR` 定义成宏。** 它们在 shader 里是真实的 attribute 名
（`attribute vec4 COLOR;`），定义成宏会把声明改写成 `attribute vec4 vec4;`，
报 `unexpected VEC3`。这三个名字看着像类型，其实是变量名。

## shader_check.py：两份合成了一份

合并版已移到上级目录的 `../shader_check.py`：skill 里的 `scripts/shader_check.py` 和「神」那边各写了一份，各自都踩过坑，合成了一份（本目录不再保留副本）。

神版的长处是**用 pcpp 做真 C 预处理**：`#ifdef` / include guard / `#if` 全部按 `-D` 求值，
再把 `#line` 还原成 glslang 能吃的形式，报错能指回真实文件与行号。我那份是逐行拼 include，
忽略条件编译——遇到 `#ifdef USE_SKINNING` 包住的 include 就展开错了。

我那份的长处是**两轮兜底**：默认先试 es300，不过再试 es100。网易有一部分 shader
只写 `// __multiversion__` 不写版本号，引擎按 GLES2 加载，里面的 `varying` 完全合法，
只在 es300 下报错。单轮 300es 会把这类误判成失败。

现在合成版两个都有。成绩：

| 目录 | 文件数 | 原来 | 现在 |
|---|---|---|---|
| `data/shaders/glsl`（开发包） | 178 | 171 / 7 | **172 / 6** |
| `vanilla_netease/shaders/glsl`（资源包） | 99 | 95 / 4 | **95 / 4** |

### 五个坑

**1. `#include "shaders/util.h"` 的前缀要剥。** 头文件平铺在 `glsl/` 下，没有 `shaders/` 这层。
pcpp 按原路径找不到，就把 `#include` 原样留在输出里，glslang 报
`required extension not requested: GL_GOOGLE_include_directive` —— 名字里带 include，
实际意思是「你留了条没展开的指令」。这一条卡掉神版 12 个失败里的 9 个。

只在源文件那一层剥。51 个 `.h` 内部带前缀的 include 是 0 处，头文件之间本来就对。

**2. `__VERSION__` 要手动补。** pcpp 不认识 GLSL 内建的它，不 `-D __VERSION__=300`
的话，`#if __VERSION__ >= 300` 全走错分支，`in`/`out` 和 `attribute`/`varying` 会选反。

**3. `UV` / `NORMAL` / `COLOR` 不能进 SHIM。** 它们是真实 attribute 名
（`attribute vec4 COLOR;`），定义成宏会把声明改写成 `attribute vec4 vec4;`。
这一条让通过率从 68 跳到 95。

**4. 自己写的 shader 找不到引擎头。** 资源包里的 shader 只 include 引擎头
（`uniformMacro.h` / `fragmentVersionCentroidUV.h` / `uniformEntityConstants.h`），
这些头在 `MCStudioDownload/game/MinecraftPE_Netease/<版本>/data/shaders/glsl`，
和资源包目录没有祖先关系。「逐级向上找 glsl/」那条兜底在这里永远失效，
报错是 `Include file 'uniformMacro.h' not found`。

现在会扫各版本目录取最新的，`NETEASE_ENGINE` 环境变量可覆盖。

顺带一个排序坑：版本目录名不能直接 `sorted()`。字符串序里 `"3.9"` > `"3.10"`，
倒序排会把最老的 3.9.0.401155 排到第一个，拿旧头文件去编新 shader。
要先转成 `(3, 10, 0, 467018)` 这样的元组再排。

**5. 带文件名的 `#line` 只有 es300 认。** 它是 `GL_GOOGLE_cpp_style_line_directive`，
es100 下给了会报「required extension not requested」。es100 只是兜底轮，关掉行指令不影响判定。

### 剩下 6 个失败是真问题，不该改

| shader | 报错 | 为什么 |
|---|---|---|
| `netease_barrier.vertex` | :44 `viewPos` 重定义 | :35 声明过，:44 在 `#else` 分支又声明。两条分支互斥，引擎只看到一条；离线把宏全展开才撞上。加 `-D AS_ENTITY_RENDERER` 就过 |
| `netease_grid_face.fragment` | :39 int 赋 float | `color.a=0;` 是真疏漏，但 ES 隐式转换宽容 |
| `netease_light_color.fragment` | :31 `pow` 无匹配 | `pow(x, 32)` 第二个参数是 int，同上 |
| `vip_entity_drawline.fragment` | :22 float*int | 同上 |
| `normal_as_color.vertex` | :17 `NORMAL.xyz / 2` | vec3 除 int，glslang 要求同类型 |
| `hb_blur.fragment` | :21 `BLUR_STEPS` 未声明 | 引擎编译时注入的宏，源文件里本来就没有 |

## 它验不了什么

**`mediump` 在桌面 GL 上是空操作，精度永远是 highp。** 所以「mediump 只有 3 位十进制」这类结论，这里验不了——它会给你虚假的通过。这条只能上真机。

**它不是网易引擎。** 宏展开后的语义、attribute 布局、uniform 绑定顺序都可能不一样。这里编过只说明语法和算术对，不代表游戏里跑得起来。

## 定位

| 工具 | 管什么 |
|---|---|
| glslangValidator（`../shader_check.py`） | 语法 |
| moderngl（这里） | 算术、颜色、矩阵 |
| 真机 | 精度、平台差异、引擎语义 |
